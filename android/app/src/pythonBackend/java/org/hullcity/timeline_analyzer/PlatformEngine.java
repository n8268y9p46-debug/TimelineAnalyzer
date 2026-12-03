package org.hullcity.timeline_analyzer;

import android.content.Context;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

final class PlatformEngine implements AnalysisEngine {
    private final PyObject engine;

    PlatformEngine(Context context) {
        if (!Python.isStarted()) Python.start(new AndroidPlatform(context));
        engine = Python.getInstance().getModule("mobile");
    }

    @Override public Object invoke(String operation, Object... args) {
        PyObject value = engine.callAttr(operation, args);
        return switch (operation) {
            case "has_reports" -> value.toBoolean();
            case "export_csv", "export_lines" -> value.toInt();
            case "configure", "close", "exit_cleanup" -> null;
            default -> value.toString();
        };
    }
}
