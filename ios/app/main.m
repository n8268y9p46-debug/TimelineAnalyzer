#import <UIKit/UIKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>
#import <WebKit/WebKit.h>
#include <string.h>

char *timeline_execute(const char *input);
void timeline_free(char *result);

static NSString *const kAiObfPrefix = @"obf1:";
static const char kAiObfMask[] = "HullCityTimelineAnalyzer#2026!KeyMask";

static NSString *ObfuscateApiKey(NSString *plain) {
    NSString *s = [plain stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
    if (s.length == 0) return @"";
    if ([s hasPrefix:kAiObfPrefix]) return s;
    NSData *data = [s dataUsingEncoding:NSUTF8StringEncoding];
    NSMutableData *out = [NSMutableData dataWithLength:data.length];
    const uint8_t *src = data.bytes;
    uint8_t *dst = out.mutableBytes;
    size_t mlen = strlen(kAiObfMask);
    for (NSUInteger i = 0; i < data.length; i++) {
        dst[i] = src[i] ^ (uint8_t)kAiObfMask[i % mlen];
    }
    return [kAiObfPrefix stringByAppendingString:[out base64EncodedStringWithOptions:0]];
}

static NSString *DeobfuscateApiKey(NSString *stored) {
    NSString *s = [stored stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
    if (s.length == 0) return @"";
    if (![s hasPrefix:kAiObfPrefix]) return s;
    NSData *data = [[NSData alloc] initWithBase64EncodedString:[s substringFromIndex:kAiObfPrefix.length] options:0];
    if (!data) return @"";
    NSMutableData *out = [NSMutableData dataWithLength:data.length];
    const uint8_t *src = data.bytes;
    uint8_t *dst = out.mutableBytes;
    size_t mlen = strlen(kAiObfMask);
    for (NSUInteger i = 0; i < data.length; i++) {
        dst[i] = src[i] ^ (uint8_t)kAiObfMask[i % mlen];
    }
    return [[NSString alloc] initWithData:out encoding:NSUTF8StringEncoding] ?: @"";
}

static NSDictionary *Execute(NSDictionary *request) {
    NSError *error;
    NSData *json = [NSJSONSerialization dataWithJSONObject:request options:0 error:&error];
    if (!json) return @{@"error": error.localizedDescription};
    NSString *input = [[NSString alloc] initWithData:json encoding:NSUTF8StringEncoding];
    char *result = timeline_execute(input.UTF8String);
    NSData *payload = [NSData dataWithBytes:result length:strlen(result)];
    timeline_free(result);
    return [NSJSONSerialization JSONObjectWithData:payload options:0 error:nil]
        ?: @{@"error": @"无法读取分析结果。"};
}

@interface TimelineController : UIViewController <WKScriptMessageHandler, WKNavigationDelegate, UIDocumentPickerDelegate>
@property(nonatomic,strong) WKWebView *web;
@property(nonatomic,strong) NSURL *picked;
@property(nonatomic,strong) NSURL *reports;
@property(nonatomic,strong) NSURL *exports;
@property(nonatomic,strong) NSURL *current;
@property(nonatomic,strong) dispatch_queue_t worker;
@property(nonatomic) BOOL busy;
@property(nonatomic) BOOL ready;
@end

@implementation TimelineController

- (void)viewDidLoad {
    [super viewDidLoad];
    self.view.backgroundColor = UIColor.systemBackgroundColor;
    self.worker = dispatch_queue_create("org.hullcity.timeline.core", DISPATCH_QUEUE_SERIAL);
    NSFileManager *files = NSFileManager.defaultManager;
    NSURL *support = [files URLsForDirectory:NSApplicationSupportDirectory inDomains:NSUserDomainMask].firstObject;
    self.reports = [support URLByAppendingPathComponent:@"TimelineReports" isDirectory:YES];
    NSURL *temporary = [files URLsForDirectory:NSCachesDirectory inDomains:NSUserDomainMask].firstObject;
    self.exports = [temporary URLByAppendingPathComponent:@"TimelineExports" isDirectory:YES];
    [files createDirectoryAtURL:self.reports withIntermediateDirectories:YES attributes:nil error:nil];
    [self.reports setResourceValue:@YES forKey:NSURLIsExcludedFromBackupKey error:nil];

    self.current = [self savedReport];

    WKWebViewConfiguration *configuration = [WKWebViewConfiguration new];
    [configuration.userContentController addScriptMessageHandler:self name:@"timeline"];
    self.web = [[WKWebView alloc] initWithFrame:CGRectZero configuration:configuration];
    self.web.navigationDelegate = self;
    self.web.translatesAutoresizingMaskIntoConstraints = NO;
    self.web.scrollView.contentInsetAdjustmentBehavior = UIScrollViewContentInsetAdjustmentNever;
    [self.view addSubview:self.web];
    UILayoutGuide *safe = self.view.safeAreaLayoutGuide;
    [NSLayoutConstraint activateConstraints:@[
        [self.web.leadingAnchor constraintEqualToAnchor:safe.leadingAnchor],
        [self.web.trailingAnchor constraintEqualToAnchor:safe.trailingAnchor],
        [self.web.topAnchor constraintEqualToAnchor:safe.topAnchor],
        [self.web.bottomAnchor constraintEqualToAnchor:safe.bottomAnchor]
    ]];
    NSURL *index = [NSBundle.mainBundle URLForResource:@"index" withExtension:@"html"];
    [self.web loadFileURL:index allowingReadAccessToURL:index.URLByDeletingLastPathComponent];
}

- (NSURL *)savedReport {
    NSFileManager *files = NSFileManager.defaultManager;
    NSString *cached = [NSUserDefaults.standardUserDefaults stringForKey:@"timeline.lastReport"];
    if (cached && [[NSUUID alloc] initWithUUIDString:cached]) {
        NSURL *path = [self.reports URLByAppendingPathComponent:cached isDirectory:YES];
        if ([files fileExistsAtPath:[path URLByAppendingPathComponent:@"report.json"].path]) return path;
    }
    NSURL *latest = nil;
    NSDate *modified = NSDate.distantPast;
    for (NSURL *folder in [files contentsOfDirectoryAtURL:self.reports includingPropertiesForKeys:nil options:0 error:nil]) {
        if (![[NSUUID alloc] initWithUUIDString:folder.lastPathComponent]) continue;
        NSURL *file = [folder URLByAppendingPathComponent:@"report.json"];
        NSDate *date = nil;
        if ([file getResourceValue:&date forKey:NSURLContentModificationDateKey error:nil] &&
            [date compare:modified] == NSOrderedDescending) {
            latest = folder;
            modified = date;
        }
    }
    return latest;
}

- (void)send:(NSString *)event data:(id)data {
    NSData *payload = [NSJSONSerialization dataWithJSONObject:@[event, data ?: NSNull.null] options:0 error:nil];
    NSString *json = [[NSString alloc] initWithData:payload encoding:NSUTF8StringEncoding];
    if (json) [self.web evaluateJavaScript:[NSString stringWithFormat:@"window.timelineReceive(...%@)", json] completionHandler:nil];
}

- (void)error:(NSString *)message {
    [self send:@"error" data:message];
}

- (void)webView:(WKWebView *)webView decidePolicyForNavigationAction:(WKNavigationAction *)action
 decisionHandler:(void (^)(WKNavigationActionPolicy))decisionHandler {
    decisionHandler(action.request.URL.isFileURL ? WKNavigationActionPolicyAllow : WKNavigationActionPolicyCancel);
}

- (void)webViewWebContentProcessDidTerminate:(WKWebView *)webView {
    self.ready = NO;
    [webView reload];
}

- (void)loadState {
    NSUserDefaults *store = NSUserDefaults.standardUserDefaults;
    NSURL *notice = [NSBundle.mainBundle URLForResource:@"notices" withExtension:@"json"];
    NSData *bytes = [NSData dataWithContentsOfURL:notice];
    NSDictionary *notices = bytes ? [NSJSONSerialization JSONObjectWithData:bytes options:0 error:nil] : nil;
    [self send:@"settings" data:@{@"lang": [store stringForKey:@"timeline.language"] ?: @"zh",
        @"source": [store stringForKey:@"timeline.script"] ?: @"", @"notices": notices ?: @{}}];
    if (self.current) {
        NSURL *saved = self.current;
        dispatch_async(self.worker, ^{
            NSDictionary *result = Execute(@{@"op": @"open", @"dir": saved.path});
            dispatch_async(dispatch_get_main_queue(), ^{
                if (result[@"value"]) [self send:@"restored" data:result[@"value"]];
                else [self error:result[@"error"]];
            });
        });
    }
}

- (void)pick {
    UIDocumentPickerViewController *picker = [[UIDocumentPickerViewController alloc]
        initForOpeningContentTypes:@[UTTypePlainText] asCopy:NO];
    picker.allowsMultipleSelection = NO;
    picker.delegate = self;
    [self presentViewController:picker animated:YES completion:nil];
}

- (void)documentPicker:(UIDocumentPickerViewController *)controller didPickDocumentsAtURLs:(NSArray<NSURL *> *)urls {
    NSURL *url = urls.firstObject;
    if (!url) return;
    if ([url.pathExtension caseInsensitiveCompare:@"txt"] != NSOrderedSame) {
        [self error:@"请选择游戏导出的 HistoryEvents TXT 日志。"];
        return;
    }
    self.picked = url;
    [self send:@"picked" data:url.lastPathComponent];
}

- (void)analyze {
    NSURL *selected = self.picked;
    if (!selected) { [self error:@"请先选择 TXT 日志。"]; return; }
    self.busy = YES;
    [self send:@"busy" data:@YES];
    NSString *name = NSUUID.UUID.UUIDString;
    NSURL *dir = [self.reports URLByAppendingPathComponent:name isDirectory:YES];
    NSString *script = [NSUserDefaults.standardUserDefaults stringForKey:@"timeline.script"] ?: @"";
    dispatch_async(self.worker, ^{
        BOOL scoped = [selected startAccessingSecurityScopedResource];
        NSFileCoordinator *coordinator = [[NSFileCoordinator alloc] initWithFilePresenter:nil];
        NSError *ioError;
        __block NSDictionary *result;
        [coordinator coordinateReadingItemAtURL:selected options:0 error:&ioError byAccessor:^(NSURL *url) {
            result = Execute(@{@"op": @"analyze", @"dir": dir.path, @"path": url.path,
                               @"name": selected.lastPathComponent, @"script": script});
        }];
        if (scoped) [selected stopAccessingSecurityScopedResource];
        if (!result[@"value"]) [NSFileManager.defaultManager removeItemAtURL:dir error:nil];
        dispatch_async(dispatch_get_main_queue(), ^{
            self.busy = NO;
            [self send:@"busy" data:@NO];
            if (result[@"value"]) {
                self.current = dir;
                [NSUserDefaults.standardUserDefaults setObject:name forKey:@"timeline.lastReport"];
                [self send:@"report" data:result[@"value"]];
            } else [self error:result[@"error"] ?: ioError.localizedDescription ?: @"无法打开所选文件。"];
        });
    });
}

- (void)repair {
    if (!self.current) return;
    NSURL *source = self.current;
    NSString *name = NSUUID.UUID.UUIDString;
    NSURL *dir = [self.reports URLByAppendingPathComponent:name isDirectory:YES];
    self.busy = YES;
    [self send:@"busy" data:@YES];
    dispatch_async(self.worker, ^{
        NSDictionary *result = Execute(@{@"op":@"repair", @"dir":source.path, @"target":dir.path});
        if (!result[@"value"]) [NSFileManager.defaultManager removeItemAtURL:dir error:nil];
        dispatch_async(dispatch_get_main_queue(), ^{
            self.busy = NO;
            [self send:@"busy" data:@NO];
            if (!result[@"value"]) { [self error:result[@"error"]]; return; }
            self.current = dir;
            [NSUserDefaults.standardUserDefaults setObject:name forKey:@"timeline.lastReport"];
            [self send:@"repaired" data:result[@"value"]];
        });
    });
}

- (void)query:(NSDictionary *)message {
    NSMutableDictionary *request = [message mutableCopy];
    request[@"dir"] = self.current.path ?: @"";
    NSString *op = request[@"op"];
    BOOL saving = [op isEqualToString:@"saveScript"];
    if (saving) request[@"op"] = @"test";
    BOOL exporting = [op isEqualToString:@"export"];
    if (exporting && !self.current) return;
    NSURL *folder = nil;
    if (exporting) {
        folder = [self.exports URLByAppendingPathComponent:NSUUID.UUID.UUIDString isDirectory:YES];
        NSError *error;
        if (![NSFileManager.defaultManager createDirectoryAtURL:folder withIntermediateDirectories:YES attributes:nil error:&error]) {
            [self error:error.localizedDescription]; return;
        }
        request[@"outputDirectory"] = folder.path;
    }
    dispatch_async(self.worker, ^{
        NSDictionary *result = Execute(request);
        dispatch_async(dispatch_get_main_queue(), ^{
            if (result[@"error"]) { [self error:result[@"error"]]; return; }
            if (saving) {
                [NSUserDefaults.standardUserDefaults setObject:request[@"script"] forKey:@"timeline.script"];
                [self send:@"scriptSaved" data:request[@"script"]];
            } else if (exporting) {
                NSURL *output = [folder URLByAppendingPathComponent:result[@"value"][@"name"] isDirectory:NO];
                UIActivityViewController *share = [[UIActivityViewController alloc] initWithActivityItems:@[output] applicationActivities:nil];
                share.popoverPresentationController.sourceView = self.view;
                share.popoverPresentationController.sourceRect = CGRectMake(CGRectGetMidX(self.view.bounds), CGRectGetMidY(self.view.bounds), 1, 1);
                [self presentViewController:share animated:YES completion:nil];
            } else {
                [self send:op data:@{@"value": result[@"value"] ?: NSNull.null, @"request": request}];
            }
        });
    });
}

- (void)closeReport:(BOOL)clear {
    self.busy = YES;
    [self send:@"busy" data:@YES];
    dispatch_async(self.worker, ^{
        NSFileManager *files = NSFileManager.defaultManager;
        NSError *error;
        for (NSURL *url in [files contentsOfDirectoryAtURL:self.reports includingPropertiesForKeys:nil options:0 error:&error]) {
            if (![[NSUUID alloc] initWithUUIDString:url.lastPathComponent]) continue;
            BOOL complete = [files fileExistsAtPath:[url URLByAppendingPathComponent:@"report.json"].path];
            if ((clear || !complete) && ![files removeItemAtURL:url error:&error]) break;
        }
        if (!error && [files fileExistsAtPath:self.exports.path]) [files removeItemAtURL:self.exports error:&error];
        dispatch_async(dispatch_get_main_queue(), ^{
            self.busy = NO;
            [self send:@"busy" data:@NO];
            if (error) { [self error:error.localizedDescription]; return; }
            self.current = nil;
            self.picked = nil;
            if (clear) [NSUserDefaults.standardUserDefaults removeObjectForKey:@"timeline.lastReport"];
            [self send:@"closed" data:@YES];
        });
    });
}

- (void)requestClose {
    if (![self savedReport]) { [self closeReport:NO]; return; }
    UIAlertController *alert = [UIAlertController alertControllerWithTitle:@"关闭分析"
        message:@"清理后需要重新分析才能查看结果和原文。"
        preferredStyle:UIAlertControllerStyleAlert];
    [alert addAction:[UIAlertAction actionWithTitle:@"取消" style:UIAlertActionStyleCancel handler:nil]];
    [alert addAction:[UIAlertAction actionWithTitle:@"保留并关闭" style:UIAlertActionStyleDefault handler:^(__unused UIAlertAction *action) {
        self.current = nil;
        self.picked = nil;
        [self send:@"closed" data:@NO];
    }]];
    [alert addAction:[UIAlertAction actionWithTitle:@"清理并关闭" style:UIAlertActionStyleDestructive handler:^(__unused UIAlertAction *action) {
        [self closeReport:YES];
    }]];
    [self presentViewController:alert animated:YES completion:nil];
}

- (void)sendAiConfig {
    NSUserDefaults *store = NSUserDefaults.standardUserDefaults;
    NSString *url = [store stringForKey:@"timeline.ai.baseUrl"] ?: @"https://api.openai.com/v1";
    NSString *key = DeobfuscateApiKey([store stringForKey:@"timeline.ai.apiKeyObf"] ?: @"");
    NSString *model = [store stringForKey:@"timeline.ai.model"] ?: @"gpt-4o-mini";
    [self send:@"aiConfig" data:@{@"baseUrl": url, @"apiKey": key, @"model": model}];
}

- (void)saveAiConfig:(NSDictionary *)body {
    NSUserDefaults *store = NSUserDefaults.standardUserDefaults;
    if ([body[@"baseUrl"] isKindOfClass:NSString.class]) {
        [store setObject:[body[@"baseUrl"] stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet]
                  forKey:@"timeline.ai.baseUrl"];
    }
    if ([body[@"apiKey"] isKindOfClass:NSString.class]) {
        [store setObject:ObfuscateApiKey(body[@"apiKey"]) forKey:@"timeline.ai.apiKeyObf"];
    }
    if ([body[@"model"] isKindOfClass:NSString.class]) {
        [store setObject:[body[@"model"] stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet]
                  forKey:@"timeline.ai.model"];
    }
}

- (void)runAiRequest:(NSDictionary *)body isTest:(BOOL)isTest {
    [self saveAiConfig:body];
    NSString *base = [[body[@"baseUrl"] isKindOfClass:NSString.class] ? body[@"baseUrl"] : @""
        stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
    while ([base hasSuffix:@"/"]) base = [base substringToIndex:base.length - 1];
    if (base.length == 0) {
        [self send:@"aiResult" data:@{@"ok": @NO, @"text": @"API Base URL 不能为空"}];
        return;
    }
    NSString *endpoint = [base hasSuffix:@"/chat/completions"] ? base : [base stringByAppendingString:@"/chat/completions"];
    NSURL *url = [NSURL URLWithString:endpoint];
    if (!url) {
        [self send:@"aiResult" data:@{@"ok": @NO, @"text": @"无效的 API Base URL"}];
        return;
    }
    NSString *apiKey = [[body[@"apiKey"] isKindOfClass:NSString.class] ? body[@"apiKey"] : @""
        stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
    NSString *model = [[body[@"model"] isKindOfClass:NSString.class] ? body[@"model"] : @""
        stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
    if (model.length == 0) model = @"gpt-4o-mini";

    NSArray *messages;
    NSNumber *maxTokens;
    if (isTest) {
        messages = @[@{@"role": @"user", @"content": @"请只回复 OK"}];
        maxTokens = @16;
    } else {
        NSString *q = [body[@"question"] isKindOfClass:NSString.class] ? body[@"question"] : @"";
        NSString *summary = [body[@"summary"] isKindOfClass:NSString.class] ? body[@"summary"] : @"";
        if (summary.length > 16000) summary = [[summary substringToIndex:16000] stringByAppendingString:@"\n…（已截断）"];
        NSString *sys = @"你是一位精通历史模拟与《骑马与砍杀2》的资深史官与战略分析师。请严格忠实于给定战史数据，绝不编造不存在的人名、城池或数字，使用清晰 Markdown 输出。";
        NSString *user = [NSString stringWithFormat:@"【分析需求】\n%@\n\n【工具提炼的战史摘要】\n%@", q, summary];
        messages = @[@{@"role": @"system", @"content": sys}, @{@"role": @"user", @"content": user}];
        maxTokens = @2400;
    }

    NSDictionary *payloadObj = @{@"model": model, @"messages": messages, @"temperature": @0.6, @"max_tokens": maxTokens, @"stream": @NO};
    NSData *payload = [NSJSONSerialization dataWithJSONObject:payloadObj options:0 error:nil];
    NSMutableURLRequest *req = [NSMutableURLRequest requestWithURL:url];
    req.HTTPMethod = @"POST";
    req.timeoutInterval = isTest ? 25.0 : 90.0;
    [req setValue:@"application/json; charset=utf-8" forHTTPHeaderField:@"Content-Type"];
    [req setValue:@"application/json" forHTTPHeaderField:@"Accept"];
    if (apiKey.length > 0) {
        [req setValue:[@"Bearer " stringByAppendingString:apiKey] forHTTPHeaderField:@"Authorization"];
    }
    req.HTTPBody = payload;

    NSURLSessionDataTask *task = [NSURLSession.sharedSession dataTaskWithRequest:req
        completionHandler:^(NSData *data, NSURLResponse *response, NSError *error) {
            NSString *reply = @"";
            BOOL ok = NO;
            if (error) {
                reply = [NSString stringWithFormat:@"网络请求失败：%@", error.localizedDescription];
            } else {
                NSInteger code = [response isKindOfClass:NSHTTPURLResponse.class] ? ((NSHTTPURLResponse *)response).statusCode : 0;
                if (code < 200 || code >= 300) {
                    NSString *raw = data ? [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding] : @"";
                    if (raw.length > 300) raw = [raw substringToIndex:300];
                    reply = [NSString stringWithFormat:@"HTTP %ld: %@", (long)code, raw ?: @""];
                } else {
                    NSDictionary *parsed = data ? [NSJSONSerialization JSONObjectWithData:data options:0 error:nil] : nil;
                    NSArray *choices = [parsed isKindOfClass:NSDictionary.class] ? parsed[@"choices"] : nil;
                    NSDictionary *first = (choices.count > 0 && [choices[0] isKindOfClass:NSDictionary.class]) ? choices[0] : nil;
                    NSDictionary *msg = [first[@"message"] isKindOfClass:NSDictionary.class] ? first[@"message"] : nil;
                    NSString *content = [msg[@"content"] isKindOfClass:NSString.class] ? msg[@"content"] : @"";
                    ok = YES;
                    reply = isTest ? [@"连接成功！模型回复：" stringByAppendingString:content] : (content.length > 0 ? content : @"（模型返回空内容）");
                }
            }
            dispatch_async(dispatch_get_main_queue(), ^{
                [self send:@"aiResult" data:@{@"ok": @(ok), @"text": reply}];
            });
        }];
    [task resume];
}

- (void)userContentController:(WKUserContentController *)controller didReceiveScriptMessage:(WKScriptMessage *)message {
    if (!message.frameInfo.isMainFrame || ![message.body isKindOfClass:NSDictionary.class]) return;
    NSDictionary *body = message.body;
    NSString *op = body[@"op"];
    if (![op isKindOfClass:NSString.class]) return;
    if ([op isEqualToString:@"ready"]) {
        if (!self.ready) { self.ready = YES; [self loadState]; }
        return;
    }
    if ([op isEqualToString:@"aiLoadConfig"]) { [self sendAiConfig]; return; }
    if ([op isEqualToString:@"aiSaveConfig"]) { [self saveAiConfig:body]; return; }
    if ([op isEqualToString:@"aiTest"]) { [self runAiRequest:body isTest:YES]; return; }
    if ([op isEqualToString:@"aiAsk"]) { [self runAiRequest:body isTest:NO]; return; }
    if ([op isEqualToString:@"lang"] && [@[@"zh",@"en",@"fr"] containsObject:body[@"value"] ?: @""]) {
        [NSUserDefaults.standardUserDefaults setObject:body[@"value"] forKey:@"timeline.language"];
        return;
    }
    if ([op isEqualToString:@"copy"] && [body[@"value"] isKindOfClass:NSString.class]) {
        UIPasteboard.generalPasteboard.string = body[@"value"];
        [self send:@"copied" data:@YES];
        return;
    }
    if (self.busy) return;
    if ([op isEqualToString:@"pick"]) [self pick];
    else if ([op isEqualToString:@"analyze"]) [self analyze];
    else if ([op isEqualToString:@"repair"]) [self repair];
    else if ([op isEqualToString:@"closeReport"]) [self requestClose];
    else if ([op isEqualToString:@"restore"]) {
        if (!self.current) {
            self.current = [self savedReport];
            if (self.current) {
                [self loadState];
            }
        }
    } else if ([@[@"page",@"detail",@"export",@"test",@"saveScript",@"debug"] containsObject:op]) [self query:body];
}
@end

@interface TimelineScene : UIResponder <UIWindowSceneDelegate>
@property(nonatomic,strong) UIWindow *window;
@end

@implementation TimelineScene
- (void)scene:(UIScene *)scene willConnectToSession:(UISceneSession *)session
      options:(UISceneConnectionOptions *)connectionOptions {
    if (![scene isKindOfClass:UIWindowScene.class]) return;
    self.window = [[UIWindow alloc] initWithWindowScene:(UIWindowScene *)scene];
    self.window.rootViewController = [TimelineController new];
    [self.window makeKeyAndVisible];
}
@end

@interface TimelineApp : UIResponder <UIApplicationDelegate>
@end

@implementation TimelineApp
- (UISceneConfiguration *)application:(UIApplication *)application
 configurationForConnectingSceneSession:(UISceneSession *)session
 options:(UISceneConnectionOptions *)options {
    UISceneConfiguration *configuration = [[UISceneConfiguration alloc]
        initWithName:@"Timeline" sessionRole:session.role];
    configuration.delegateClass = TimelineScene.class;
    return configuration;
}
@end

int main(int argc, char **argv) {
    @autoreleasepool { return UIApplicationMain(argc, argv, nil, NSStringFromClass(TimelineApp.class)); }
}
