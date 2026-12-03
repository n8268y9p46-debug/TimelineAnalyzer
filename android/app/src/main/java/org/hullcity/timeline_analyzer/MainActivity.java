package org.hullcity.timeline_analyzer;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.res.Configuration;
import android.database.Cursor;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.content.res.ColorStateList;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.OpenableColumns;
import android.text.Editable;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;


import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.util.Locale;
import java.util.Comparator;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;

public final class MainActivity extends Activity {
    private static final int OPEN_LOG = 1;
    private static final int SAVE_RESULT = 2;
    private static final int PAGE_SIZE = 200;
    private static final int DESKTOP = 0xfff0f0f0;
    private static final int INK = 0xff222222;
    private static final int MUTED = 0xff595959;
    private static final String VERSION = "V" + BuildConfig.VERSION_NAME;
    private static final String TITLE = "Timeline Analyzer" + (BuildConfig.RUST_ENGINE ? " Rust " : " ") + VERSION;
    private static final String SELECT_LOG = "请选择 HistoryEvents 日志（.txt）。";
    private static final String UNKNOWN = "未识别";
    private static final String DEBUG_EMAIL = "debug@hullcity.org.uk";
    private static final String[] TABS = {
            "概览 / 体检", "国家实体", "复国事件", "灭亡事件", "事件分类", "未识别原文"
    };
    private static final String[] LANGUAGE_LABELS = {"中文", "English", "Français"};
    private static final String[] LANGUAGE_CODES = {"zh", "en", "fr"};
    private static final int[][] WIDTHS = {
            {210, 90, 60, 60, 60, 60, 70, 60, 70, 70, 60, 60, 70, 80, 90, 110, 180, 170, 50},
            {70, 55, 55, 230, 90, 65, 100, 78, 110, 110},
            {65, 55, 55, 240, 90, 65, 230},
            {180, 90, 80, 620}
    };

    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ProgressCallback callback = new ProgressCallback();
    private AnalysisEngine engine;
    private File sessionDirectory;
    private JSONObject info = new JSONObject();
    private JSONObject result = new JSONObject();
    private Uri input;
    private String inputName = "";
    private String scriptSource = "";
    private String lang = "zh";
    private String filter = "";
    private int tab;
    private int tabScroll;
    private int unknownPage;
    private int exportLevel = 1;
    private Export pendingExport;
    private boolean busy;
    private boolean running;
    private int progress;
    private String statusKey = "就绪：请选择一个历史事件 txt 文件";
    private Object[] statusArguments = {};
    private String failure = "";
    private LinearLayout root;
    private LinearLayout panel;
    private TextView status;
    private ProgressBar progressBar;
    private Button runButton;
    private Button pickButton;
    private Button exportButton;
    private Button languageButton;
    private boolean exitPromptOpen;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        lang = getPreferences(MODE_PRIVATE).getString("lang", "zh");
        scriptSource = getPreferences(MODE_PRIVATE).getString("recognitionScript", "");
        String savedUri = getPreferences(MODE_PRIVATE).getString("sourceUri", null);
        String savedName = getPreferences(MODE_PRIVATE).getString("sourceName", "");
        if (savedUri != null && isLogName(savedName)) {
            input = Uri.parse(savedUri);
            inputName = savedName;
            statusKey = "已选择文件，点击「开始分析」";
        } else if (savedUri != null) {
            forgetSource();
            statusKey = SELECT_LOG;
        }
        busy = true;
        render();
        submit(() -> {
            File staging = new File(getCacheDir(), "timeline-staging");
            Files.createDirectories(staging.toPath());
            sessionDirectory = Files.createTempDirectory(staging.toPath(), "run-").toFile();
            engine = new PlatformEngine(getApplicationContext());
            engine.invoke("configure", new File(getFilesDir(), "timeline-cache").getPath(),
                    getApplicationInfo().nativeLibraryDir);
            return new JSONObject[]{getInfo(lang), getResult(lang)};
        }, loaded -> {
            info = loaded[0];
            result = loaded[1];
            if (result.has("total")) {
                progress = 100;
                statusKey = "已恢复上次分析";
            }
            busy = false;
            render();
            if (info.has("cacheNotice")) textDialog(tr("提示"), info.optString("cacheNotice"), false);
        });
    }

    @Override public void onConfigurationChanged(Configuration configuration) {
        super.onConfigurationChanged(configuration);
        render();
    }

    @Override protected void onDestroy() {
        worker.execute(() -> {
            if (engine != null) engine.invoke("close");
        });
        worker.shutdown();
        super.onDestroy();
    }

    @Override public void onBackPressed() {
        requestExit();
    }

    private void requestExit() {
        if (exitPromptOpen) return;
        if (busy) {
            android.widget.Toast.makeText(this, tr("正在处理，请稍候。"), android.widget.Toast.LENGTH_SHORT).show();
            return;
        }
        if (engine == null) {
            finish();
            return;
        }
        busy = true;
        updateControls();
        submit(() -> engine.flag("has_reports"), hasReport -> {
            busy = false;
            if (!hasReport) {
                finishWithCleanup(false);
                return;
            }
            exitPromptOpen = true;
            AlertDialog dialog = new AlertDialog.Builder(this).setTitle(tr("退出"))
                    .setMessage(tr("清理缓存后，下次打开需要重新分析才能查看结果和原文。"))
                    .setNegativeButton(tr("保留并退出"), (ignored, which) -> finish())
                    .setNeutralButton(tr("取消"), null)
                    .setPositiveButton(tr("清理并退出"), (ignored, which) -> finishWithCleanup(true))
                    .create();
            dialog.setOnDismissListener(ignored -> exitPromptOpen = false);
            dialog.show();
        });
    }

    private void finishWithCleanup(boolean removeReports) {
        busy = true;
        updateControls();
        submit(() -> {
            try {
                engine.invoke("exit_cleanup", removeReports);
                try (var paths = Files.walk(sessionDirectory.getParentFile().toPath())) {
                    for (var path : paths.sorted(Comparator.reverseOrder()).collect(java.util.stream.Collectors.toList())) {
                        Files.deleteIfExists(path);
                    }
                }
                return true;
            } catch (Exception error) {
                android.util.Log.w("TimelineAnalyzer", "Cache cleanup incomplete", error);
                return false;
            }
        }, success -> {
            if (!success) {
                android.widget.Toast.makeText(this, tr("无法完整清理缓存"), android.widget.Toast.LENGTH_LONG).show();
            }
            finish();
        });
    }

    private void render() {
        boolean horizontal = getResources().getConfiguration().orientation == Configuration.ORIENTATION_LANDSCAPE;
        root = vertical();
        root.setBackgroundColor(DESKTOP);
        root.setFocusableInTouchMode(true);
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets bars = insets.getInsets(
                        WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                view.setPadding(bars.left + dp(8), bars.top, bars.right + dp(8), bars.bottom);
            }
            return insets;
        });
        root.setPadding(dp(8), 0, dp(8), 0);
        if (Build.VERSION.SDK_INT >= 30) getWindow().setDecorFitsSystemWindows(false);
        setContentView(root);
        root.requestFocus();

        TextView title = label(TITLE, 14, INK);
        title.setGravity(Gravity.CENTER_VERTICAL);
        if (horizontal) title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        root.addView(title, new LinearLayout.LayoutParams(-1, dp(horizontal ? 24 : 28)));

        LinearLayout toolbar = row();
        pickButton = button(tr("选择文件…"), view -> pick());
        exportButton = button(tr("导出当前表 CSV"), view -> guard(this::exportOptions));
        runButton = button(tr(running ? "取消" : "开始分析"), view -> {
            if (running) callback.cancel = true;
            else guard(this::analyze);
        });
        TextView filename = label(inputName.isEmpty() ? result.optString("name", tr("尚未选择文件")) : inputName, 13, INK);
        filename.setSingleLine(true);
        filename.setEllipsize(TextUtils.TruncateAt.MIDDLE);
        filename.setGravity(Gravity.CENTER_VERTICAL);
        toolbar.addView(pickButton);
        if (horizontal) {
            toolbar.addView(filename, new LinearLayout.LayoutParams(0, -1, 1));
            toolbar.addView(exportButton);
            toolbar.addView(runButton);
        } else {
            toolbar.addView(runButton, new LinearLayout.LayoutParams(0, -2, 1));
            toolbar.addView(exportButton, new LinearLayout.LayoutParams(0, -2, 1.3f));
        }
        root.addView(toolbar);
        if (!horizontal) root.addView(filename, new LinearLayout.LayoutParams(-1, dp(26)));

        LinearLayout progressRow = horizontal ? row() : vertical();
        progressRow.setGravity(Gravity.CENTER_VERTICAL);
        progressBar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        if (horizontal) progressRow.addView(progressBar, new LinearLayout.LayoutParams(0, dp(9), 1));
        status = label("", 12, MUTED);
        status.setSingleLine(true);
        status.setEllipsize(TextUtils.TruncateAt.END);
        if (horizontal) status.setPadding(dp(10), 0, 0, 0);
        progressRow.addView(status, new LinearLayout.LayoutParams(horizontal ? dp(260) : -1, dp(20)));
        if (!horizontal) progressRow.addView(progressBar, new LinearLayout.LayoutParams(-1, dp(7)));
        root.addView(progressRow);

        HorizontalScrollView tabs = new HorizontalScrollView(this);
        tabs.setHorizontalScrollBarEnabled(false);
        tabs.setOnScrollChangeListener((view, x, y, oldX, oldY) -> tabScroll = x);
        LinearLayout strip = row();
        tabs.addView(strip);
        JSONArray customTabs = result.optJSONArray("tabs");
        int tabCount = (customTabs != null && customTabs.length() > 0) ? customTabs.length() : TABS.length;
        if (tab >= tabCount) tab = 0;
        for (int index = 0; index < tabCount; index++) {
            final int chosen = index;
            String tabLabel = (customTabs != null && index < customTabs.length() && !customTabs.optString(index).isEmpty())
                    ? customTabs.optString(index) : tr(TABS[Math.min(index, TABS.length - 1)]);
            Button control = button(tabLabel, view -> {
                tab = chosen;
                render();
            });
            mark(control, tab == index ? Color.WHITE : 0xffe9e9e9, tab == index ? 0xff799fc3 : 0xffc3c3c3);
            control.setSelected(tab == index);
            if (tab == index) control.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
            strip.addView(control);
        }
        root.addView(tabs, new LinearLayout.LayoutParams(-1, dp(43)));
        int restoredScroll = tabScroll;
        tabs.post(() -> tabs.scrollTo(restoredScroll, 0));

        panel = vertical();
        panel.setBackgroundColor(Color.WHITE);
        root.addView(panel, new LinearLayout.LayoutParams(-1, 0, 1));
        showPanel();

        LinearLayout footer = row();
        footer.addView(label(tr("语言"), 12, MUTED));
        languageButton = button(languageLabel(), view -> languages());
        footer.addView(languageButton);
        TextView translation = label("AI translation", 11, MUTED);
        translation.setSingleLine();
        translation.setEllipsize(TextUtils.TruncateAt.END);
        footer.addView(translation, new LinearLayout.LayoutParams(0, -2, 1));
        boolean showDebug = horizontal;
        if (showDebug) footer.addView(button("Debug", view -> debug()));
        footer.addView(label(VERSION, 11, MUTED));
        Button aiBtn = button("AI", view -> AiApiClient.openDialog(this, result));
        aiBtn.setContentDescription("AI 执笔 / API");
        footer.addView(aiBtn);
        Button help = button("?", view -> help());
        help.setContentDescription(tr("语言支持说明"));
        footer.addView(help);
        Button script = button("JS", view -> editScript());
        script.setContentDescription(tr("JavaScript 识别脚本"));
        footer.addView(script);
        Button notice = button("!", view -> showNotice());
        notice.setContentDescription(tr("关于本工具"));
        footer.addView(notice);
        root.addView(footer);
        updateControls();
    }

    private String currentTabKind() {
        JSONArray kinds = result.optJSONArray("tabKinds");
        if (kinds != null && tab >= 0 && tab < kinds.length()) {
            return kinds.optString(tab, "overview");
        }
        return switch (tab) {
            case 0 -> "overview";
            case 1 -> "entities";
            case 2 -> "restores";
            case 3 -> "deaths";
            case 4 -> "categories";
            default -> "unknown";
        };
    }

    private void showPanel() {
        panel.removeAllViews();
        String kind = currentTabKind();
        if ("overview".equals(kind)) {
            ScrollView scroll = new ScrollView(this);
            LinearLayout body = vertical();
            String text = failure.isEmpty() ? result.optString("summary") : failure;
            if (failure.isEmpty() && result.has("name")) {
                int newline = text.indexOf('\n');
                TextView reportName = label(tr("文件：") + result.optString("name"), 14, INK);
                reportName.setSingleLine(true);
                reportName.setEllipsize(TextUtils.TruncateAt.MIDDLE);
                reportName.setPadding(dp(10), dp(9), dp(10), 0);
                body.addView(reportName, new LinearLayout.LayoutParams(-1, -2));
                if (newline >= 0) text = text.substring(newline + 1);
            }
            TextView overview = label(text, 14, INK);
            overview.setTextIsSelectable(true);
            overview.setPadding(dp(10), dp(9), dp(10), dp(9));
            body.addView(overview);
            scroll.addView(body);
            panel.addView(scroll, new LinearLayout.LayoutParams(-1, -1));
        } else if ("unknown".equals(kind)) {
            showUnknown();
        } else {
            showTable();
        }
    }

    private void showTable() {
        LinearLayout bar = row();
        int tableIndex = tab - 1;
        String kind = currentTabKind();
        boolean isBl = "bannerlord".equals(result.optString("game"));
        String hintText = switch (kind) {
            case "entities" -> isBl ? "轻触行查看该王国编年史" : "轻触行查看该国存亡年表";
            case "settlements" -> "轻触行查看该城池易主编年史";
            case "restores" -> isBl ? "轻触行查看该战局详细时间轴" : "轻触某行 → 查看该条事件的原文";
            case "categories" -> "轻触任意类别 → 查看该类别下的全部事件原文";
            default -> "轻触某行 → 查看详细内容";
        };
        EditText search = null;
        if (isBl || "entities".equals(kind)) {
            search = new EditText(this);
            search.setSingleLine();
            search.setTextSize(13);
            search.setHint(isBl ? "关键词筛选:" : tr("筛选（名称/基础国名）:"));
            search.setText(filter);
            bar.addView(search, new LinearLayout.LayoutParams(0, dp(42), 1));
        }
        TextView instruction = label(tr(hintText), 12, MUTED);
        instruction.setSingleLine(true);
        instruction.setEllipsize(TextUtils.TruncateAt.END);
        bar.addView(instruction, new LinearLayout.LayoutParams(0, -2, 1.25f));
        panel.addView(bar);
        JSONArray fields = array(array(result.optJSONArray("headers")).optJSONArray(tableIndex));
        if (fields.length() == 0 && tableIndex >= 0 && tableIndex < 4) {
            fields = array(array(info.optJSONArray("headers")).optJSONArray(tableIndex));
        }
        JSONArray values = array(array(result.optJSONArray("tables")).optJSONArray(tableIndex));
        int[] widths;
        if (isBl) {
            widths = new int[Math.max(1, fields.length())];
            for (int i = 0; i < widths.length; i++) {
                widths[i] = (i == widths.length - 1) ? 280 : (i == 0 ? 110 : 95);
            }
        } else {
            widths = WIDTHS[Math.max(0, Math.min(tableIndex, WIDTHS.length - 1))];
        }
        DesktopTable table = new DesktopTable(this, fields, values, widths, this::tr,
                selected -> openRow(tableIndex, selected));
        panel.addView(table, new LinearLayout.LayoutParams(-1, 0, 1));
        if (search != null) {
            table.filter(filter);
            watch(search, value -> {
                filter = value;
                table.filter(value);
            });
        }
    }

    private void showUnknown() {
        LinearLayout bar = row();
        TextView hint = label(tr("规则未能归类的原始行（规则未覆盖，或原文本身残缺）"), 12, MUTED);
        hint.setSingleLine(true);
        hint.setEllipsize(TextUtils.TruncateAt.END);
        bar.addView(hint, new LinearLayout.LayoutParams(0, -2, 1));
        bar.addView(button(tr("重新检查识别"), view -> repair()));
        bar.addView(button(tr("导出这些行"), view -> guard(() -> save(Export.raw(UNKNOWN, "")))));
        panel.addView(bar);
        if (!result.has("total")) return;
        LinearLayout target = vertical();
        panel.addView(target, new LinearLayout.LayoutParams(-1, 0, 1));
        requestPage(UNKNOWN, "", unknownPage, contents -> {
            if (target.getParent() != panel || tab != 5) return;
            addRawPage(target, contents, unknownPage, next -> {
                unknownPage = next;
                showPanel();
            });
        });
    }

    private void openRow(int index, JSONArray selected) {
        if (busy) return;
        String kind = currentTabKind();
        boolean isBl = "bannerlord".equals(result.optString("game"));
        if ("entities".equals(kind) || (isBl && "settlements".equals(kind))) {
            String name = selected.optString(0);
            String language = lang;
            submit(() -> engine.text("entity_detail", language, name),
                    text -> textDialog((isBl ? "编年史 · " : tr("存亡年表 · ")) + name, text, false));
        } else if (isBl && "restores".equals(kind)) {
            String warKey = selected.optString(1) + " vs " + selected.optString(2);
            String language = lang;
            submit(() -> engine.text("entity_detail", language, warKey),
                    text -> textDialog("战局时间轴 · " + warKey, text, false));
        } else if ("categories".equals(kind)) {
            new CategoryDialog(selected.optString(4), selected.optString(0), selected.optInt(1)).show();
        } else {
            String raw = selected.optString(selected.length() - 1, "");
            textDialog(tr("事件原文"), raw.isEmpty() ? tr("（无原文）") : raw, true);
        }
    }

    private void pick() {
        Intent chooser = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        chooser.setType("text/plain");
        chooser.addCategory(Intent.CATEGORY_OPENABLE);
        launch(chooser, OPEN_LOG);
    }

    @Override protected void onActivityResult(int request, int code, Intent data) {
        super.onActivityResult(request, code, data);
        if (code != RESULT_OK || data == null || data.getData() == null) {
            if (request == SAVE_RESULT) pendingExport = null;
            return;
        }
        Uri uri = data.getData();
        if (request == OPEN_LOG) {
            String name = documentName(uri);
            if (!isLogName(name)) {
                textDialog(tr("提示"), tr(SELECT_LOG), false);
                return;
            }
            input = uri;
            inputName = name;
            try {
                getContentResolver().takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION);
                getPreferences(MODE_PRIVATE).edit().putString("sourceUri", uri.toString())
                        .putString("sourceName", inputName).apply();
            } catch (SecurityException ignored) {
                forgetSource();
            }
            setStatus("已选择文件，点击「开始分析」");
            render();
        } else if (request == SAVE_RESULT && pendingExport != null) {
            Export current = pendingExport;
            pendingExport = null;
            writeExport(uri, current);
        }
    }

    private static boolean isLogName(String name) {
        return name.toLowerCase(Locale.ROOT).endsWith(".txt");
    }

    private void forgetSource() {
        getPreferences(MODE_PRIVATE).edit().remove("sourceUri").remove("sourceName").apply();
    }

    private String documentName(Uri uri) {
        try (Cursor cursor = getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME},
                null, null, null)) {
            if (cursor != null && cursor.moveToFirst() && cursor.getString(0) != null) return cursor.getString(0);
        } catch (RuntimeException ignored) {
            // Some providers return a stream without document metadata.
        }
        return uri.getLastPathSegment() == null ? "HistoryEvents.txt" : uri.getLastPathSegment();
    }

    private void analyze() {
        if (input == null || busy) return;
        Uri selected = input;
        String name = inputName;
        String language = lang;
        String source = scriptSource;
        callback.cancel = false;
        busy = running = true;
        failure = "";
        progress = 0;
        setStatus("正在读取文件…");
        submit(() -> {
            File log = File.createTempFile("history-", ".txt", sessionDirectory);
            try {
                try (InputStream read = getContentResolver().openInputStream(selected);
                     OutputStream write = new FileOutputStream(log)) {
                    if (read == null) throw new IOException("The document provider returned no data.");
                    byte[] buffer = new byte[65536];
                    int count;
                    while (!callback.cancel && (count = read.read(buffer)) != -1) write.write(buffer, 0, count);
                }
                if (callback.cancel) return new AnalysisRead("cancelled", null);
                ui.post(() -> { if (running) setStatus("正在解析…"); });
                String outcome = engine.text("run", log.getPath(), name, source, callback);
                return new AnalysisRead(outcome, "ok".equals(outcome) ? getResult(language) : null);
            } finally {
                log.delete();
            }
        }, loaded -> {
            busy = running = false;
            if ("ok".equals(loaded.outcome())) {
                result = loaded.data();
                unknownPage = 0;
                progress = 100;
                setStatus("完成：%s 条事件", format(result.optInt("total")));
            } else {
                progress = result.has("total") ? 100 : 0;
                if ("cancelled".equals(loaded.outcome())) {
                    setStatus("已取消");
                } else {
                    setStatus("解析失败");
                    String reason = "encoding".equals(loaded.outcome())
                            ? "无法按 UTF-8 读取这个日志。请将 TXT 文件另存为 UTF-8 后重试。"
                            : "文件内容不是纯文本日志。请重新选择游戏导出的 HistoryEvents.txt 文件。";
                    textDialog(tr("提示"), tr(reason), false);
                }
            }
            showPanel();
        });
    }

    private record AnalysisRead(String outcome, JSONObject data) {}

    public final class ProgressCallback {
        private volatile boolean cancel;
        public boolean cancelled() { return cancel; }
        public void update(int count) {
            ui.post(() -> {
                if (!running || destroyed()) return;
                progress = Math.min(95, count / 9000);
                setStatus("已读 %s 行…", format(count));
            });
        }
    }

    private void repair() {
        if (!hasData() || busy) return;
        String language = lang;
        busy = true;
        updateControls();
        submit(() -> {
            JSONObject stats = new JSONObject(engine.text("repair"));
            return new JSONObject[]{stats, getResult(language)};
        }, response -> {
            busy = false;
            result = response[1];
            unknownPage = 0;
            showPanel();
            JSONObject stats = response[0];
            StringBuilder detail = new StringBuilder();
            stats.keys().forEachRemaining(key -> {
                if (detail.length() > 0) detail.append("、");
                detail.append(tr(key)).append(" ").append(stats.optInt(key));
            });
            textDialog(tr(stats.length() == 0 ? "提示" : "重新检查完成"),
                    stats.length() == 0 ? tr("没有发现可修复的残缺行") : tr("已根据可识别的一侧补全：") + detail, false);
        });
    }

    private void exportOptions() {
        if (!hasData() || busy) return;
        String kind = currentTabKind();
        boolean isBl = "bannerlord".equals(result.optString("game"));
        if (isBl) {
            String exportKind = "overview".equals(kind) ? "entities" : kind;
            save(new Export(exportKind, "", "", 1));
            return;
        }
        switch (kind) {
            case "restores" -> { save(new Export("restores", "", "", 1)); return; }
            case "deaths" -> { save(new Export("deaths", "", "", 1)); return; }
            case "categories" -> { save(new Export("categories", "", "", 1)); return; }
            case "unknown" -> { save(Export.raw(UNKNOWN, "")); return; }
            default -> {}
        }
        String[] levels = {
                tr("简洁（约 9 列：国名 / 政体 / 起止年 / 国祚 / 复国 / 灭亡 / 状态）"),
                tr("标准（19 列：当前表格的全部字段）"),
                tr("详细（标准字段 + 傀儡时长 / 独立年 / 年表摘要，最全）")
        };
        int[] choice = {exportLevel};
        new AlertDialog.Builder(this).setTitle(tr("导出国家实体表"))
                .setSingleChoiceItems(levels, exportLevel, (dialog, index) -> choice[0] = index)
                .setNegativeButton(tr("关闭"), null)
                .setPositiveButton(tr("导出"), (dialog, which) -> {
                    exportLevel = choice[0];
                    save(new Export("entities", "", "", exportLevel));
                }).show();
    }

    private record Export(String kind, String category, String query, int level) {
        static Export raw(String category, String query) { return new Export("raw", category, query, -1); }
        boolean csv() { return !kind.equals("raw"); }

        String label() {
            return switch (kind) {
                case "ruler" -> "主角纪事";
                case "battles" -> "关键战役";
                case "settlements" -> "城池易手";
                case "entities" -> "国家实体" + new String[]{"简单", "标准", "详细"}[Math.max(0, Math.min(level, 2))];
                case "restores" -> "复国事件";
                case "deaths" -> "灭亡事件";
                case "categories" -> "事件分类汇总";
                default -> category.equals(UNKNOWN) ? "未识别原文" : "事件分类" + category;
            };
        }
    }

    private void save(Export data) {
        if (!hasData() || busy) return;
        pendingExport = data;
        String name = ExportFilename.create(result.optString("name"), data.label(), data.csv() ? ".csv" : ".txt");
        Intent chooser = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        chooser.setType(data.csv() ? "text/csv" : "text/plain");
        chooser.addCategory(Intent.CATEGORY_OPENABLE);
        chooser.putExtra(Intent.EXTRA_TITLE, name);
        launch(chooser, SAVE_RESULT);
    }

    private void writeExport(Uri uri, Export data) {
        String language = lang;
        busy = true;
        updateControls();
        submit(() -> {
            File temp = File.createTempFile("export-", ".tmp", sessionDirectory);
            try {
                int count = data.csv()
                        ? engine.number("export_csv", temp.getPath(), language, data.level(), data.kind())
                        : engine.number("export_lines", temp.getPath(), data.category(), data.query());
                try (OutputStream output = getContentResolver().openOutputStream(uri, "wt")) {
                    if (output == null) throw new IOException("The document provider returned no output stream.");
                    Files.copy(temp.toPath(), output);
                }
                return count;
            } finally {
                temp.delete();
            }
        }, count -> {
            busy = false;
            textDialog(tr("完成"), String.format(Locale.ROOT, tr("已导出 %d 行：\n%s"), count, documentName(uri)), false);
        });
    }

    private void languages() {
        new AlertDialog.Builder(this).setTitle(tr("语言"))
                .setItems(LANGUAGE_LABELS, (dialog, index) -> {
                    if (lang.equals(LANGUAGE_CODES[index])) return;
                    String language = LANGUAGE_CODES[index];
                    busy = true;
                    updateControls();
                    submit(() -> new JSONObject[]{getInfo(language), getResult(language)}, loaded -> {
                        lang = language;
                        info = loaded[0];
                        result = loaded[1];
                        busy = false;
                        getPreferences(MODE_PRIVATE).edit().putString("lang", lang).apply();
                        render();
                    });
                }).setNegativeButton(tr("关闭"), null).show();
    }

    private String languageLabel() {
        for (int index = 0; index < LANGUAGE_CODES.length; index++) {
            if (lang.equals(LANGUAGE_CODES[index])) return LANGUAGE_LABELS[index];
        }
        return LANGUAGE_LABELS[0];
    }

    private boolean failedChecks() { return array(info.optJSONArray("checks")).length() > 0; }

    private void guard(Runnable next) {
        next.run();
    }

    private void help() {
        new AlertDialog.Builder(this).setTitle(tr("语言支持说明")).setMessage(info.optString("help"))
                .setNeutralButton("Debug", (dialog, which) -> debug())
                .setPositiveButton(tr("关闭"), null).show();
    }

    private void showNotice() {
        new AlertDialog.Builder(this).setTitle(tr("关于本工具"))
                .setMessage(info.optString("notice"))
                .setNeutralButton(tr("第三方许可"), (dialog, which) -> {
                    if (engine == null) return;
                    submit(() -> engine.text("third_party"),
                            text -> textDialog(tr("第三方许可"), text, false));
                })
                .setPositiveButton(tr("关闭"), null).show();
    }

    private void editScript() {
        if (busy || engine == null) return;
        LinearLayout body = vertical();
        body.setPadding(dp(16), dp(8), dp(16), dp(4));
        body.addView(label(tr(info.optString("scriptHelp")), 13, INK));
        EditText code = new EditText(this);
        code.setTypeface(Typeface.MONOSPACE);
        code.setTextSize(13);
        code.setGravity(Gravity.TOP | Gravity.START);
        code.setHorizontallyScrolling(true);
        code.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE
                | android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        code.setText(scriptSource);
        code.setHint("function recognize(text, context) { return null; }");
        body.addView(code, new LinearLayout.LayoutParams(-1, dp(170)));
        EditText sample = new EditText(this);
        sample.setSingleLine();
        sample.setHint(tr("试运行原文"));
        body.addView(sample, new LinearLayout.LayoutParams(-1, -2));
        LinearLayout controls = row();
        controls.addView(button(tr("填入示例"), view -> {
            if (code.length() == 0 || code.getText().toString().equals(scriptSource)) {
                code.setText(info.optString("scriptExample"));
                sample.setText("自定义：边境节庆");
            }
        }));
        TextView outcome = label("", 13, INK);
        outcome.setTextIsSelectable(true);
        Button test = button(tr("试运行"), view -> {});
        controls.addView(test);
        body.addView(controls);
        body.addView(outcome);
        ScrollView scroll = new ScrollView(this);
        scroll.addView(body);
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle(tr("JavaScript 识别脚本"))
                .setView(scroll).setNegativeButton(tr("取消"), null)
                .setPositiveButton(tr("保存"), null).create();
        dialog.getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        dialog.show();
        Button save = dialog.getButton(AlertDialog.BUTTON_POSITIVE);
        test.setOnClickListener(view -> runScriptEditor(dialog, code, sample, outcome, test, save, false));
        save.setOnClickListener(view -> runScriptEditor(dialog, code, sample, outcome, test, save, true));
    }

    private void runScriptEditor(AlertDialog dialog, EditText code, EditText sample, TextView outcome,
                                 Button test, Button save, boolean persist) {
        String source = code.getText().toString();
        String inputText = persist ? null : sample.getText().toString();
        test.setEnabled(false);
        save.setEnabled(false);
        submit(() -> new JSONObject(engine.text("script_action", source, inputText)), checked -> {
            if (!dialog.isShowing()) return;
            test.setEnabled(true);
            save.setEnabled(true);
            if (checked.has("error")) {
                outcome.setText(checked.optString("error"));
            } else if (persist) {
                scriptSource = source;
                getPreferences(MODE_PRIVATE).edit().putString("recognitionScript", source).apply();
                dialog.dismiss();
            } else {
                outcome.setText(checked.optString("output"));
            }
        });
    }

    private void debug() {
        JSONArray checks = array(info.optJSONArray("checks"));
        String report = TITLE + "\nAndroid API " + Build.VERSION.SDK_INT + "\n"
                + (failedChecks() ? info.optString("warningLabel") + " " + checks : tr("自检通过"))
                + "\n\n" + DEBUG_EMAIL;
        new AlertDialog.Builder(this).setTitle("Debug").setMessage(report)
                .setNeutralButton(DEBUG_EMAIL, (dialog, which) -> launch(
                        new Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:" + DEBUG_EMAIL)), 0))
                .setPositiveButton(tr("关闭"), null).show();
    }

    private void textDialog(String title, String text, boolean copy) {
        TextView content = label(text, 14, INK);
        content.setTextIsSelectable(true);
        content.setPadding(dp(20), dp(12), dp(20), dp(8));
        ScrollView scroll = new ScrollView(this);
        scroll.addView(content);
        AlertDialog.Builder dialog = new AlertDialog.Builder(this).setTitle(title).setView(scroll)
                .setPositiveButton(tr("关闭"), null);
        if (copy) dialog.setNeutralButton(tr("复制"), (ignored, which) -> {
            android.content.ClipboardManager clipboard = getSystemService(android.content.ClipboardManager.class);
            clipboard.setPrimaryClip(android.content.ClipData.newPlainText(title, text));
            setStatus("已复制到剪贴板");
        });
        dialog.show();
    }

    private void requestPage(String category, String query, int page, Consumer<JSONObject> display) {
        submit(() -> new JSONObject(engine.text("lines", category, query, page * PAGE_SIZE, PAGE_SIZE)),
                display);
    }

    private void addRawPage(LinearLayout destination, JSONObject contents, int page, Consumer<Integer> change) {
        int total = contents.optInt("total");
        JSONArray lines = array(contents.optJSONArray("lines"));
        String[] values = new String[lines.length()];
        for (int index = 0; index < values.length; index++) values[index] = lines.optString(index);
        ListView list = new ListView(this);
        list.setDividerHeight(0);
        list.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_list_item_1, values));
        list.setOnItemClickListener((parent, view, index, id) -> textDialog(tr("事件原文"), values[index], true));
        destination.addView(list, new LinearLayout.LayoutParams(-1, 0, 1));
        LinearLayout controls = row();
        Button previous = button(tr("上一页"), view -> change.accept(page - 1));
        previous.setEnabled(page > 0);
        Button next = button(tr("下一页"), view -> change.accept(page + 1));
        next.setEnabled((page + 1) * PAGE_SIZE < total);
        int start = total == 0 ? 0 : page * PAGE_SIZE + 1;
        String range = start + "–" + (page * PAGE_SIZE + lines.length());
        TextView count = label(String.format(Locale.ROOT, tr("共 %d 条"), total) + "    " + range, 12, MUTED);
        count.setGravity(Gravity.CENTER);
        controls.addView(previous);
        controls.addView(count, new LinearLayout.LayoutParams(0, -2, 1));
        controls.addView(next);
        destination.addView(controls);
    }

    private final class CategoryDialog {
        private final String category;
        private final String name;
        private final int total;
        private String query = "";
        private LinearLayout body;
        private AlertDialog dialog;
        private int revision;
        private Runnable delayed;

        CategoryDialog(String category, String name, int total) {
            this.category = category;
            this.name = name;
            this.total = total;
        }

        void show() {
            LinearLayout layout = vertical();
            LinearLayout bar = row();
            EditText search = new EditText(MainActivity.this);
            search.setSingleLine();
            search.setHint(tr("筛选:"));
            bar.addView(search, new LinearLayout.LayoutParams(0, dp(45), 1));
            bar.addView(button(tr("导出这些行"), view -> guard(() -> save(Export.raw(category, query)))));
            layout.addView(bar);
            body = vertical();
            layout.addView(body, new LinearLayout.LayoutParams(-1, 0, 1));
            dialog = new AlertDialog.Builder(MainActivity.this)
                    .setTitle(String.format(Locale.ROOT, tr("事件明细 · %s（%d 条）"), name, total))
                    .setView(layout).setPositiveButton(tr("关闭"), null).create();
            watch(search, value -> {
                query = value.trim();
                revision++;
                if (delayed != null) ui.removeCallbacks(delayed);
                delayed = () -> { if (dialog.isShowing()) load(0); };
                ui.postDelayed(delayed, 230);
            });
            dialog.show();
            dialog.getWindow().setLayout(-1, Math.round(getResources().getDisplayMetrics().heightPixels * .86f));
            dialog.getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
            load(0);
        }

        private void load(int page) {
            int request = ++revision;
            requestPage(category, query, page, contents -> {
                if (!dialog.isShowing() || request != revision) return;
                body.removeAllViews();
                addRawPage(body, contents, page, this::load);
            });
        }
    }

    private JSONObject getInfo(String language) throws Exception {
        return new JSONObject(engine.text("info", language));
    }

    private JSONObject getResult(String language) throws Exception {
        return new JSONObject(engine.text("result", language));
    }

    private boolean hasData() {
        if (result.has("total")) return true;
        textDialog(tr("提示"), tr("还没有可导出的数据"), false);
        return false;
    }

    private boolean destroyed() { return isFinishing() || isDestroyed(); }

    private <T> void submit(java.util.concurrent.Callable<T> action, Consumer<T> complete) {
        worker.execute(() -> {
            try {
                T value = action.call();
                ui.post(() -> {
                    if (destroyed()) return;
                    complete.accept(value);
                    updateControls();
                });
            } catch (Exception error) {
                android.util.Log.e("TimelineAnalyzer", "Operation failed", error);
                ui.post(() -> {
                    if (destroyed()) return;
                    if (running) {
                        failure = tr("解析失败") + "\n\n" + error;
                        tab = 0;
                        setStatus("解析失败");
                    }
                    busy = running = false;
                    render();
                    textDialog(tr("提示"), error.toString(), false);
                });
            }
        });
    }

    private void launch(Intent intent, int request) {
        try {
            if (request == 0) startActivity(intent);
            else startActivityForResult(intent, request);
        } catch (ActivityNotFoundException error) {
            textDialog(tr("提示"), error.getLocalizedMessage(), false);
        }
    }

    private void setStatus(String key, Object... arguments) {
        statusKey = key;
        statusArguments = arguments;
        updateControls();
    }

    private void updateControls() {
        status.setText(statusArguments.length == 0 ? tr(statusKey)
                : String.format(Locale.ROOT, tr(statusKey), statusArguments));
        progressBar.setProgress(progress);
        pickButton.setEnabled(!busy && engine != null);
        runButton.setEnabled(running || (!busy && input != null && engine != null));
        runButton.setText(tr(running ? "取消" : "开始分析"));
        exportButton.setEnabled(!busy && engine != null);
        languageButton.setEnabled(!busy && engine != null);
    }

    private String tr(String key) {
        JSONObject translations = info.optJSONObject("tr");
        return translations == null ? key : translations.optString(key, key);
    }

    private static JSONArray array(JSONArray value) { return value == null ? new JSONArray() : value; }
    private static String format(int number) { return String.format(Locale.ROOT, "%,d", number); }

    private void watch(EditText edit, Consumer<String> changed) {
        edit.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence text, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence text, int start, int before, int count) {
                changed.accept(text.toString());
            }
            @Override public void afterTextChanged(Editable text) {}
        });
    }

    private LinearLayout vertical() {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        return layout;
    }

    private LinearLayout row() {
        LinearLayout layout = new LinearLayout(this);
        layout.setGravity(Gravity.CENTER_VERTICAL);
        return layout;
    }

    private TextView label(String value, int size, int color) {
        TextView text = new TextView(this);
        text.setText(value);
        text.setTextSize(size);
        text.setTextColor(color);
        return text;
    }

    private Button button(String title, View.OnClickListener click) {
        Button button = new Button(this);
        button.setText(title);
        button.setAllCaps(false);
        button.setTextSize(13);
        button.setTextColor(new ColorStateList(new int[][]{new int[]{-android.R.attr.state_enabled}, new int[]{}},
                new int[]{0xff929292, INK}));
        button.setMinHeight(dp(40));
        button.setMinimumHeight(dp(40));
        button.setMinWidth(dp(38));
        button.setMinimumWidth(dp(38));
        button.setPadding(dp(7), 0, dp(7), 0);
        button.setSingleLine(true);
        button.setEllipsize(TextUtils.TruncateAt.END);
        LinearLayout.LayoutParams layout = new LinearLayout.LayoutParams(-2, dp(40));
        layout.setMargins(dp(2), dp(2), dp(2), dp(2));
        button.setLayoutParams(layout);
        mark(button, 0xffededed, 0xffadadad);
        button.setOnClickListener(click);
        return button;
    }

    private void mark(View view, int fill, int stroke) {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(fill);
        shape.setCornerRadius(dp(2));
        shape.setStroke(dp(1), stroke);
        view.setBackground(new RippleDrawable(ColorStateList.valueOf(0x280078d7), shape, null));
    }

    private int dp(int size) { return Math.round(size * getResources().getDisplayMetrics().density); }
}
