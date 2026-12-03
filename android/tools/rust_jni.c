#include <jni.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef int32_t (*progress_fn)(void *, size_t);
extern char *timeline_execute_with_progress(const char *, progress_fn, void *);
extern void timeline_free(char *);

typedef struct {
    JNIEnv *env;
    jobject listener;
    jmethodID cancelled;
    jmethodID update;
    size_t last;
} Progress;

static int32_t progress(void *context, size_t lines) {
    Progress *p = context;
    if ((*p->env)->CallBooleanMethod(p->env, p->listener, p->cancelled)) return 0;
    if (lines - p->last >= 40000) {
        (*p->env)->CallVoidMethod(p->env, p->listener, p->update, (jint)lines);
        p->last = lines;
    }
    return !(*p->env)->ExceptionCheck(p->env);
}

JNIEXPORT jbyteArray JNICALL Java_org_hullcity_timeline_1analyzer_PlatformEngine_execute(
        JNIEnv *env, jclass type, jbyteArray request, jobject listener) {
    (void)type;
    jsize count = (*env)->GetArrayLength(env, request);
    char *input = malloc((size_t)count + 1);
    if (!input) {
        (*env)->ThrowNew(env, (*env)->FindClass(env, "java/lang/OutOfMemoryError"), "Rust input");
        return NULL;
    }
    (*env)->GetByteArrayRegion(env, request, 0, count, (jbyte *)input);
    input[count] = 0;
    Progress state = {.env = env, .listener = listener};
    if (listener) {
        jclass clazz = (*env)->GetObjectClass(env, listener);
        state.cancelled = (*env)->GetMethodID(env, clazz, "cancelled", "()Z");
        state.update = (*env)->GetMethodID(env, clazz, "update", "(I)V");
    }
    if ((*env)->ExceptionCheck(env)) {
        free(input);
        return NULL;
    }
    char *output = timeline_execute_with_progress(input, listener ? progress : NULL, &state);
    free(input);
    jsize size = (jsize)strlen(output);
    jbyteArray reply = (*env)->ExceptionCheck(env) ? NULL : (*env)->NewByteArray(env, size);
    if (reply) (*env)->SetByteArrayRegion(env, reply, 0, size, (const jbyte *)output);
    timeline_free(output);
    return reply;
}
