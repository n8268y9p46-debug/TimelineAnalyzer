package org.hullcity.timeline_analyzer;

interface AnalysisEngine {
    Object invoke(String operation, Object... arguments);

    default String text(String operation, Object... arguments) {
        return (String) invoke(operation, arguments);
    }

    default boolean flag(String operation, Object... arguments) {
        return (Boolean) invoke(operation, arguments);
    }

    default int number(String operation, Object... arguments) {
        return (Integer) invoke(operation, arguments);
    }
}
