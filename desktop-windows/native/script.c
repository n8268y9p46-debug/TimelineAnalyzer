#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "quickjs.h"

#ifdef _WIN32
#include <windows.h>
#define API __declspec(dllexport)
static int64_t now_ms(void) { return (int64_t)GetTickCount64(); }
#else
#include <time.h>
#define API __attribute__((visibility("default")))
static int64_t now_ms(void) {
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (int64_t)now.tv_sec * 1000 + now.tv_nsec / 1000000;
}
#endif

typedef struct {
    JSRuntime *runtime;
    JSContext *context;
    JSValue recognize;
    int64_t deadline;
} Script;

static int interrupted(JSContext *context, void *opaque) {
    (void)context;
    Script *script = opaque;
    return now_ms() >= script->deadline;
}

static char *copy_text(const char *text, size_t size) {
    char *copy = malloc(size + 1);
    if (copy) {
        memcpy(copy, text, size);
        copy[size] = 0;
    }
    return copy;
}

static char *exception_text(JSContext *context) {
    JSValue exception = JS_GetException(context);
    size_t size = 0;
    const char *text = JS_ToCStringLen(context, &size, exception);
    const char *fallback = "JavaScript error";
    char *message = text && size <= 65536
        ? copy_text(text, size) : copy_text(fallback, strlen(fallback));
    if (text) JS_FreeCString(context, text);
    JS_FreeValue(context, exception);
    return message;
}

API void timeline_js_free(void *pointer) { free(pointer); }

API void timeline_js_close(Script *script) {
    if (!script) return;
    if (script->context) {
        JS_FreeValue(script->context, script->recognize);
        JS_FreeContext(script->context);
    }
    if (script->runtime) JS_FreeRuntime(script->runtime);
    free(script);
}

API Script *timeline_js_open(const char *source, size_t length, char **error) {
    *error = NULL;
    Script *script = calloc(1, sizeof(*script));
    if (!script) return NULL;
    script->recognize = JS_UNDEFINED;
    script->runtime = JS_NewRuntime();
    if (!script->runtime) goto failed;
    JS_SetMemoryLimit(script->runtime, 24 * 1024 * 1024);
    JS_SetMaxStackSize(script->runtime, 256 * 1024);
    JS_SetInterruptHandler(script->runtime, interrupted, script);
    script->context = JS_NewContext(script->runtime);
    if (!script->context) goto failed;
    JSContext *context = script->context;
    script->deadline = now_ms() + 500;
    JSValue evaluated = JS_Eval(context, source, length, "recognize.js", JS_EVAL_TYPE_GLOBAL);
    if (JS_IsException(evaluated)) {
        *error = exception_text(context);
        goto failed;
    }
    JS_FreeValue(context, evaluated);
    evaluated = JS_Eval(context, "recognize", 9, "recognize.js", JS_EVAL_TYPE_GLOBAL);
    if (JS_IsException(evaluated) || !JS_IsFunction(context, evaluated)) {
        const char *message = "Define a function named recognize.";
        *error = copy_text(message, strlen(message));
        JS_FreeValue(context, evaluated);
        goto failed;
    }
    script->recognize = evaluated;
    return script;
failed:
    timeline_js_close(script);
    return NULL;
}

API char *timeline_js_call(Script *script, const char *line, size_t size,
                          const char *metadata, size_t metadata_size, char **error) {
    *error = NULL;
    JSContext *context = script->context;
    script->deadline = now_ms() + 100;
    JSValue args[] = {
        JS_NewStringLen(context, line, size),
        JS_ParseJSON(context, metadata, metadata_size, "context.json")
    };
    JSValue value = JS_EXCEPTION;
    if (!JS_IsException(args[0]) && !JS_IsException(args[1])) {
        value = JS_Call(context, script->recognize, JS_UNDEFINED, 2, args);
    }
    JS_FreeValue(context, args[0]);
    JS_FreeValue(context, args[1]);
    if (JS_IsException(value)) {
        *error = exception_text(context);
        return NULL;
    }
    if (JS_IsUndefined(value) || JS_IsNull(value)) {
        JS_FreeValue(context, value);
        return copy_text("null", 4);
    }
    if (JS_IsPromise(value) || (!JS_IsString(value) && !JS_IsObject(value))) {
        JS_FreeValue(context, value);
        const char *message = "Return null, normalized text, or {category: '…'}.";
        *error = copy_text(message, strlen(message));
        return NULL;
    }
    JSValue json = JS_JSONStringify(context, value, JS_UNDEFINED, JS_UNDEFINED);
    JS_FreeValue(context, value);
    if (JS_IsException(json)) {
        *error = exception_text(context);
        return NULL;
    }
    size_t length = 0;
    const char *text = JS_IsString(json) ? JS_ToCStringLen(context, &length, json) : NULL;
    char *output = text && length <= 65536 ? copy_text(text, length) : NULL;
    if (text) JS_FreeCString(context, text);
    JS_FreeValue(context, json);
    if (!output) {
        const char *message = "Invalid or oversized JavaScript output.";
        *error = copy_text(message, strlen(message));
    }
    return output;
}
