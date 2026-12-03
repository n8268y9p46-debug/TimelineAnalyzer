package org.hullcity.timeline_analyzer;

import java.nio.charset.StandardCharsets;

final class ExportFilename {
    private ExportFilename() {}

    static String create(String source, String category, String extension) {
        int separator = Math.max(source.lastIndexOf('/'), source.lastIndexOf('\\'));
        String basename = source.substring(separator + 1);
        int dot = basename.lastIndexOf('.');
        String stem = clean(dot > 0 ? basename.substring(0, dot) : basename);
        if (stem.isEmpty()) stem = "HistoryEvents";
        String label = limit(clean(category), 120);
        if (label.isEmpty()) label = "分析结果";
        String suffix = "TimelineAnalyzer" + label + extension;
        return limit(stem, 240 - suffix.getBytes(StandardCharsets.UTF_8).length) + suffix;
    }

    private static String clean(String value) {
        return value.replaceAll("[<>:\"/\\\\|?*\\x00-\\x1F\\x7F]", "_")
                .replaceAll("^[ .]+|[ .]+$", "");
    }

    private static String limit(String text, int maxBytes) {
        int bytes = 0;
        int offset = 0;
        while (offset < text.length()) {
            int letter = text.codePointAt(offset);
            int next = letter <= 0x7f ? 1 : letter <= 0x7ff ? 2 : letter <= 0xffff ? 3 : 4;
            if (bytes + next > maxBytes) break;
            bytes += next;
            offset += Character.charCount(letter);
        }
        return text.substring(0, offset);
    }
}
