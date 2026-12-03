package org.hullcity.timeline_analyzer;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Comparator;
import java.util.Locale;
import java.util.UUID;
import java.util.stream.Collectors;

final class PlatformEngine implements AnalysisEngine {
    static { System.loadLibrary("timeline_rust"); }

    private static native byte[] execute(byte[] input, MainActivity.ProgressCallback callback);

    private final JSONObject resources;
    private File cache;
    private File active;
    private JSONObject report;
    private String cacheNotice;

    PlatformEngine(Context context) throws IOException, JSONException {
        try (var stream = context.getAssets().open("notices.json")) {
            // InputStream.readAllBytes is unavailable on the app's older Android targets.
            var bytes = new java.io.ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int count;
            while ((count = stream.read(buffer)) != -1) bytes.write(buffer, 0, count);
            resources = new JSONObject(new String(bytes.toByteArray(), StandardCharsets.UTF_8));
        }
    }

    private static JSONObject args(Object... fields) throws JSONException {
        JSONObject request = new JSONObject();
        for (int i = 0; i < fields.length; i += 2) {
            if (fields[i + 1] != null) request.put((String) fields[i], fields[i + 1]);
        }
        return request;
    }

    private Object call(JSONObject request, MainActivity.ProgressCallback callback) throws JSONException {
        if (!request.has("dir") && active != null) request.put("dir", active.getPath());
        byte[] reply = execute(request.toString().getBytes(StandardCharsets.UTF_8), callback);
        JSONObject envelope = new JSONObject(new String(reply, StandardCharsets.UTF_8));
        if (envelope.has("error")) throw new IllegalArgumentException(envelope.getString("error"));
        return envelope.get("value");
    }

    private Object call(Object... request) throws JSONException {
        return call(args(request), null);
    }

    @Override public Object invoke(String operation, Object... a) {
        try {
            return switch (operation) {
                case "configure" -> { configure((String) a[0]); yield null; }
                case "info" -> info((String) a[0]).toString();
                case "result" -> result((String) a[0]).toString();
                case "run" -> run((String) a[0], (String) a[1], (String) a[2],
                        (MainActivity.ProgressCallback) a[3]);
                case "repair" -> repair().toString();
                case "entity_detail" -> detail((String) a[1]);
                case "lines" -> lines((String) a[0], (String) a[1], (Integer) a[2]).toString();
                case "export_csv" -> ((Number) call("op", "export", "target", a[0], "level", a[2], "kind", a[3])).intValue();
                case "export_lines" -> exportLines((String) a[0], (String) a[1], (String) a[2]);
                case "script_action" -> scriptAction((String) a[0], (String) a[1]).toString();
                case "third_party" -> resources.getString("license");
                case "has_reports" -> hasReports();
                case "exit_cleanup" -> { cleanup((Boolean) a[0]); yield null; }
                case "close" -> null;
                default -> throw new IllegalArgumentException("Unknown operation: " + operation);
            };
        } catch (IOException | JSONException error) {
            throw new IllegalStateException(error);
        }
    }

    private void configure(String path) throws IOException, JSONException {
        cache = new File(path);
        Files.createDirectories(cache.toPath());
        File[] directories = reportDirectories();
        Arrays.sort(directories, Comparator.comparingLong((File item) -> new File(item, "report.json").lastModified()).reversed());
        for (File item : directories) {
            File marker = new File(item, "report.json");
            if (!marker.isFile()) continue;
            try {
                report = (JSONObject) call("op", "open", "dir", item.getPath());
                active = item;
                cacheNotice = null;
                return;
            } catch (IllegalArgumentException error) {
                if (cacheNotice == null) cacheNotice = error.getMessage();
            }
        }
    }

    private File[] reportDirectories() {
        File[] matches = cache.listFiles(file -> file.isDirectory() && file.getName().matches("[0-9a-f-]{36}"));
        return matches == null ? new File[0] : matches;
    }

    private boolean hasReports() {
        for (File item : reportDirectories()) if (new File(item, "report.json").isFile()) return true;
        return false;
    }

    private void cleanup(boolean clear) throws IOException {
        for (File item : reportDirectories()) {
            if (clear || !new File(item, "report.json").isFile()) remove(item);
        }
    }

    private static void remove(File item) throws IOException {
        if (!item.exists()) return;
        try (var paths = Files.walk(item.toPath())) {
            for (Path path : paths.sorted(Comparator.reverseOrder()).collect(Collectors.toList())) Files.deleteIfExists(path);
        }
    }

    private File nextReport() { return new File(cache, UUID.randomUUID().toString()); }

    private String run(String input, String name, String script, MainActivity.ProgressCallback progress)
            throws IOException, JSONException {
        File next = nextReport();
        try {
            JSONObject request = args("op", "analyze", "dir", next.getPath(), "path", input, "name", name, "script", script);
            report = (JSONObject) call(request, progress);
            active = next;
            return "ok";
        } catch (IllegalArgumentException error) {
            remove(next);
            if (progress.cancelled() || error.getMessage().equals("已取消")) return "cancelled";
            if (error.getMessage().startsWith("请选择") || error.getMessage().contains("二进制")) return "binary";
            if (error.getMessage().startsWith("日志不是") || error.getMessage().startsWith("日志含有")) return "encoding";
            throw error;
        }
    }

    private JSONObject repair() throws IOException, JSONException {
        File next = nextReport();
        try {
            JSONObject data = (JSONObject) call("op", "repair", "target", next.getPath());
            int count = data.getInt("count");
            if (count == 0) { remove(next); return args(); }
            report = data.getJSONObject("report");
            active = next;
            return args("已归类", count);
        } catch (IllegalArgumentException error) {
            remove(next);
            throw error;
        }
    }

    private JSONObject translations(String lang) throws JSONException {
        JSONObject translations = new JSONObject();
        if ("zh".equals(lang)) return translations;
        int index = "en".equals(lang) ? 0 : 1;
        JSONObject shared = resources.getJSONObject("translations");
        for (var keys = shared.keys(); keys.hasNext();) {
            String key = keys.next();
            translations.put(key, shared.getJSONArray(key).getString(index));
        }
        JSONObject android = resources.getJSONObject("androidTranslations").getJSONObject(lang);
        for (var keys = android.keys(); keys.hasNext();) {
            String key = keys.next();
            translations.put(key, android.getString(key));
        }
        return translations;
    }

    private JSONObject info(String lang) throws JSONException {
        JSONObject checks = (JSONObject) call("op", "debug");
        JSONArray failures = new JSONArray();
        if (!resources.optBoolean("valid")) failures.put("notice");
        if (!checks.optBoolean("quickjs") || checks.optInt("rules") == 0) failures.put("engine");
        return args("tr", translations(lang), "cacheNotice", cacheNotice,
                "warning", resources.getJSONObject("warning").getString(lang),
                "warningLabel", resources.getJSONObject("warningLabels").getString(lang), "checks", failures,
                "headers", resources.getJSONArray("headers"), "notice", resources.getJSONObject("notice").getString(lang),
                "help", resources.getJSONObject("help").getString(lang), "scriptHelp", resources.getString("scriptHelp"),
                "scriptExample", resources.getString("scriptExample"));
    }

    private JSONObject result(String lang) throws JSONException {
        if (report == null) return args();
        JSONObject tr = translations(lang);
        JSONArray categories = report.getJSONArray("categories");
        JSONArray categoryRows = new JSONArray();
        int total = report.getInt("total");
        for (int index = 0; index < categories.length(); index++) {
            JSONObject category = categories.getJSONObject(index);
            String label = category.getString("label");
            int count = category.getInt("count");
            categoryRows.put(new JSONArray().put(tr.optString(label, label)).put(count)
                    .put(String.format(Locale.ROOT, "%.2f%%", count * 100d / Math.max(1,total)))
                    .put(category.getString("example")).put(label));
        }
        JSONArray entities = report.getJSONArray("entities");
        if ("bannerlord".equals(report.optString("game"))) {
            JSONObject blHeaders = report.optJSONObject("blHeaders");
            JSONArray headers = new JSONArray()
                    .put(blHeaders != null ? blHeaders.optJSONArray("ruler") : new JSONArray())
                    .put(blHeaders != null ? blHeaders.optJSONArray("restores") : new JSONArray())
                    .put(blHeaders != null ? blHeaders.optJSONArray("battles") : new JSONArray())
                    .put(blHeaders != null ? blHeaders.optJSONArray("settlements") : new JSONArray())
                    .put(blHeaders != null ? blHeaders.optJSONArray("entities") : new JSONArray())
                    .put(blHeaders != null ? blHeaders.optJSONArray("deaths") : new JSONArray())
                    .put(resources.getJSONArray("headers").getJSONArray(3));
            JSONArray tabs = new JSONArray()
                    .put("战史总览").put("主角纪事").put("战争账本").put("关键战役")
                    .put("城池易手").put("王国势力").put("英雄英烈录").put("事件分类");
            JSONArray tabKinds = new JSONArray()
                    .put("overview").put("ruler").put("restores").put("battles")
                    .put("settlements").put("entities").put("deaths").put("categories");
            JSONArray tables = new JSONArray()
                    .put(report.optJSONArray("ruler") != null ? report.optJSONArray("ruler") : new JSONArray())
                    .put(report.optJSONArray("restores") != null ? report.optJSONArray("restores") : new JSONArray())
                    .put(report.optJSONArray("battles") != null ? report.optJSONArray("battles") : new JSONArray())
                    .put(report.optJSONArray("settlements") != null ? report.optJSONArray("settlements") : new JSONArray())
                    .put(entities)
                    .put(report.optJSONArray("deaths") != null ? report.optJSONArray("deaths") : new JSONArray())
                    .put(categoryRows);
            return args("game", "bannerlord", "summary", report.optString("summary"),
                    "name", report.getString("name"), "tabs", tabs, "tabKinds", tabKinds,
                    "headers", headers, "total", total, "unknown", report.getInt("unrecognized"),
                    "tables", tables);
        }
        StringBuilder summary = new StringBuilder(report.getString("name"));
        String[][] metrics = {
                {"日志语言", report.getString("locale")},
                {"年份区块", report.getString("headers")},
                {"总行数", report.getString("lines")},
                {"事件总数", report.getString("total")},
                {"实体总数", String.valueOf(entities.length())},
                {"复国事件数", report.getString("restorationEvents")},
                {"灭亡事件数", String.valueOf(report.getJSONArray("deaths").length())},
                {"未识别", report.getString("unrecognized")},
        };
        for (String[] metric : metrics) summary.append("\n").append(tr.optString(metric[0],metric[0])).append("  ").append(metric[1]);
        return args("summary", summary.toString(), "name", report.getString("name"),
                "headers", resources.getJSONArray("headers"), "total", total, "unknown", report.getInt("unrecognized"),
                "tables", new JSONArray().put(entities).put(report.getJSONArray("restores"))
                        .put(report.getJSONArray("deaths")).put(categoryRows));
    }

    private int categoryId(String label) throws JSONException {
        JSONArray categories = report.getJSONArray("categories");
        for (int i = 0; i < categories.length(); i++) {
            JSONObject row = categories.getJSONObject(i);
            if (row.getString("label").equals(label)) return row.getInt("id");
        }
        return -1;
    }

    private JSONObject lines(String category, String query, int offset) throws JSONException {
        int id = categoryId(category);
        return id < 0 ? args("total", 0, "lines", new JSONArray())
                : (JSONObject) call("op", "page", "id", id, "filter", query, "offset", offset);
    }

    private int exportLines(String target, String category, String query) throws IOException, JSONException {
        int id = categoryId(category);
        if (id < 0) { Files.write(new File(target).toPath(), new byte[]{(byte)0xef,(byte)0xbb,(byte)0xbf}); return 0; }
        return ((Number) call("op", "export", "id", id, "filter", query, "target", target)).intValue();
    }

    private String detail(String name) throws JSONException {
        JSONObject result = (JSONObject) call("op", "detail", "name", name);
        if (result.has("bannerlord_detail")) {
            JSONObject bd = result.getJSONObject("bannerlord_detail");
            return bd.optString("title", name) + "\n\n" + bd.optString("text", "");
        }
        JSONObject entity = result.getJSONObject("entity");
        StringBuilder text = new StringBuilder(name).append("\n").append(entity.getString("base"))
                .append(" · ").append(entity.getString("form")).append("\n\n");
        if (!entity.isNull("found")) text.append("建国  ").append(entity.getInt("found")).append("\n");
        JSONArray cycles = result.getJSONArray("cycles");
        for (int i = 0; i < cycles.length(); i++) {
            JSONObject cycle = cycles.getJSONObject(i);
            text.append(cycle.getInt("start")).append(" → ").append(cycle.getInt("end"));
            if (cycle.getBoolean("inferred")) text.append(" · 推断");
            text.append("\n");
        }
        for (String relationship : new String[]{"puppet", "independent"}) {
            JSONArray values = entity.getJSONArray(relationship);
            for (int i = 0; i < values.length(); i++) {
                JSONArray item = values.getJSONArray(i);
                text.append("\n").append(item.getInt(0)).append("  ")
                        .append("puppet".equals(relationship) ? "傀儡 " : "独立 ").append(item.getString(1));
            }
        }
        JSONArray history = entity.getJSONArray("history");
        for (int i = 0; i < history.length(); i++) {
            JSONObject event = history.getJSONObject(i);
            text.append("\n").append(event.getString("kind")).append("  ").append(event.getString("raw"));
        }
        return text.toString();
    }

    private JSONObject scriptAction(String source, String sample) throws JSONException {
        try { return args("output", String.valueOf(call("op", "test", "script", source, "sample", sample))); }
        catch (IllegalArgumentException error) { return args("error", error.getMessage()); }
    }
}
