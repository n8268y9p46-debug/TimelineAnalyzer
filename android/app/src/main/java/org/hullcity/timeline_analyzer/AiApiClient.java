package org.hullcity.timeline_analyzer;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.util.Base64;
import android.view.Gravity;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * OpenAI-compatible external LLM API client for Android.
 * Stores API keys with lightweight local XOR+Base64 obfuscation ("obf1:") in SharedPreferences.
 */
final class AiApiClient {
    private static final String PREFS = "timeline_ai_api";
    private static final String OBF_PREFIX = "obf1:";
    private static final byte[] OBF_MASK = "HullCityTimelineAnalyzer#2026!KeyMask".getBytes(StandardCharsets.UTF_8);
    private static final ExecutorService NET = Executors.newSingleThreadExecutor();
    private static final Handler UI = new Handler(Looper.getMainLooper());

    private static final String[] PRESET_NAMES = {
            "《史记》风卡拉迪亚通史",
            "当前战局深度战略推演",
            "最惨烈战争与转折点复盘",
            "列强兴衰与政治风波总结",
            "自由提问（在下方输入）"
    };

    private static final String[] PRESET_PROMPTS = {
            "请根据提供的战史数据，用半文半白、类似《史记》/《资治通鉴》的史家笔法，撰写一篇结构严谨的编年史通史：分为「天下大势」「核心血战纪实」「名城兴替」「英烈与斩首录」「主角列传」五个章节，严禁编造数据中不存在的城池、人名或数字。",
            "请作为军事参谋，深度分析当前正在进行的每一场战争：对比双方伤亡、攻城战绩、军力与多线作战压力，指出当前最危险的战线、最值得优先夺取的战略要地，以及给主角家族的下一步具体作战与外交建议。",
            "请从数据中挑出伤亡最惨重、影响最深远的 2~3 场战争或关键战役，逐场复盘其起因、转折点、双方伤亡交换比、城池得失以及对后续大陆格局的连锁影响。",
            "请总结各大王国的兴衰轨迹（含已覆灭王国与豪门叛逃/城池叛乱），点评谁是当前卡拉迪亚真正霸主、谁已显露颓势，并梳理斩首/战死领主事件背后的派系恩怨。",
            ""
    };

    static String obfuscateKey(String plain) {
        if (plain == null) return "";
        String s = plain.trim();
        if (s.isEmpty()) return "";
        if (s.startsWith(OBF_PREFIX)) return s;
        byte[] data = s.getBytes(StandardCharsets.UTF_8);
        byte[] out = new byte[data.length];
        for (int i = 0; i < data.length; i++) {
            out[i] = (byte) (data[i] ^ OBF_MASK[i % OBF_MASK.length]);
        }
        return OBF_PREFIX + Base64.encodeToString(out, Base64.NO_WRAP);
    }

    static String deobfuscateKey(String stored) {
        if (stored == null) return "";
        String s = stored.trim();
        if (s.isEmpty()) return "";
        if (!s.startsWith(OBF_PREFIX)) return s;
        try {
            byte[] data = Base64.decode(s.substring(OBF_PREFIX.length()), Base64.DEFAULT);
            byte[] out = new byte[data.length];
            for (int i = 0; i < data.length; i++) {
                out[i] = (byte) (data[i] ^ OBF_MASK[i % OBF_MASK.length]);
            }
            return new String(out, StandardCharsets.UTF_8);
        } catch (Exception ignored) {
            return "";
        }
    }

    private static String normalizeEndpoint(String baseUrl) {
        String u = baseUrl == null ? "" : baseUrl.trim();
        while (u.endsWith("/")) u = u.substring(0, u.length() - 1);
        if (u.isEmpty()) throw new IllegalArgumentException("API Base URL 不能为空");
        if (u.endsWith("/chat/completions")) return u;
        return u + "/chat/completions";
    }

    private static String callApi(String baseUrl, String apiKey, String model, JSONArray messages, int maxTokens) throws Exception {
        String endpoint = normalizeEndpoint(baseUrl);
        HttpURLConnection conn = (HttpURLConnection) new URL(endpoint).openConnection();
        conn.setRequestMethod("POST");
        conn.setConnectTimeout(25000);
        conn.setReadTimeout(90000);
        conn.setDoOutput(true);
        conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
        conn.setRequestProperty("Accept", "application/json");
        if (apiKey != null && !apiKey.trim().isEmpty()) {
            conn.setRequestProperty("Authorization", "Bearer " + apiKey.trim());
        }

        JSONObject body = new JSONObject();
        body.put("model", (model == null || model.trim().isEmpty()) ? "gpt-4o-mini" : model.trim());
        body.put("messages", messages);
        body.put("temperature", 0.6);
        body.put("max_tokens", maxTokens);
        body.put("stream", false);

        byte[] payload = body.toString().getBytes(StandardCharsets.UTF_8);
        try (OutputStream os = conn.getOutputStream()) {
            os.write(payload);
        }

        int code = conn.getResponseCode();
        InputStream stream = code >= 200 && code < 300 ? conn.getInputStream() : conn.getErrorStream();
        StringBuilder sb = new StringBuilder();
        if (stream != null) {
            try (BufferedReader br = new BufferedReader(new InputStreamReader(stream, StandardCharsets.UTF_8))) {
                String line;
                while ((line = br.readLine()) != null) sb.append(line).append('\n');
            }
        }
        String resp = sb.toString().trim();
        if (code < 200 || code >= 300) {
            throw new IllegalStateException("HTTP " + code + ": " + (resp.length() > 300 ? resp.substring(0, 300) : resp));
        }
        JSONObject parsed = new JSONObject(resp);
        JSONArray choices = parsed.optJSONArray("choices");
        if (choices == null || choices.length() == 0) {
            throw new IllegalStateException("API 返回中缺少 choices 字段");
        }
        JSONObject msg = choices.getJSONObject(0).optJSONObject("message");
        return msg != null ? msg.optString("content", "") : "";
    }

    static void openDialog(Activity activity, JSONObject result) {
        SharedPreferences prefs = activity.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        float density = activity.getResources().getDisplayMetrics().density;
        int pad = Math.round(14 * density);

        LinearLayout root = new LinearLayout(activity);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(pad, pad / 2, pad, pad / 2);

        TextView hint = new TextView(activity);
        hint.setText("直连 OpenAI / DeepSeek / 通义千问 / 硅基流动等 OpenAI 兼容接口（API Key 本地混淆保存）");
        hint.setTextSize(12);
        hint.setTextColor(0xff595959);
        root.addView(hint);

        EditText urlEdit = new EditText(activity);
        urlEdit.setSingleLine(true);
        urlEdit.setHint("API Base URL（如 https://api.deepseek.com/v1）");
        urlEdit.setText(prefs.getString("base_url", "https://api.openai.com/v1"));
        root.addView(urlEdit);

        EditText keyEdit = new EditText(activity);
        keyEdit.setSingleLine(true);
        keyEdit.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        keyEdit.setHint("API Key（sk-...）");
        keyEdit.setText(deobfuscateKey(prefs.getString("api_key_obf", "")));
        root.addView(keyEdit);

        EditText modelEdit = new EditText(activity);
        modelEdit.setSingleLine(true);
        modelEdit.setHint("模型名（如 gpt-4o-mini / deepseek-chat）");
        modelEdit.setText(prefs.getString("model", "gpt-4o-mini"));
        root.addView(modelEdit);

        Spinner presetSpinner = new Spinner(activity);
        ArrayAdapter<String> adapter = new ArrayAdapter<>(activity, android.R.layout.simple_spinner_dropdown_item, PRESET_NAMES);
        presetSpinner.setAdapter(adapter);
        root.addView(presetSpinner);

        EditText questionEdit = new EditText(activity);
        questionEdit.setHint("可选：补充自定义分析问题（留空则按上方预设生成）");
        questionEdit.setMinLines(2);
        questionEdit.setGravity(Gravity.TOP | Gravity.START);
        root.addView(questionEdit);

        LinearLayout btnRow = new LinearLayout(activity);
        btnRow.setOrientation(LinearLayout.HORIZONTAL);
        Button testBtn = new Button(activity);
        testBtn.setText("测试连接");
        Button askBtn = new Button(activity);
        askBtn.setText("开始 AI 执笔");
        Button copyBtn = new Button(activity);
        copyBtn.setText("复制结果");
        btnRow.addView(testBtn);
        btnRow.addView(askBtn);
        btnRow.addView(copyBtn);
        root.addView(btnRow);

        TextView outputView = new TextView(activity);
        outputView.setTextSize(13);
        outputView.setTextColor(0xff222222);
        outputView.setTextIsSelectable(true);
        outputView.setPadding(0, Math.round(8 * density), 0, Math.round(8 * density));
        outputView.setText("就绪：填好 API 信息后点击「测试连接」或「开始 AI 执笔」。");
        root.addView(outputView);

        ScrollView scroll = new ScrollView(activity);
        scroll.addView(root);

        AlertDialog dialog = new AlertDialog.Builder(activity)
                .setTitle("AI 执笔 / 外部 API")
                .setView(scroll)
                .setPositiveButton("保存并关闭", (d, w) -> savePrefs(prefs, urlEdit, keyEdit, modelEdit))
                .create();

        copyBtn.setOnClickListener(v -> {
            ClipboardManager cm = (ClipboardManager) activity.getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("TimelineAnalyzer AI", outputView.getText()));
                Toast.makeText(activity, "已复制结果到剪贴板", Toast.LENGTH_SHORT).show();
            }
        });

        testBtn.setOnClickListener(v -> {
            savePrefs(prefs, urlEdit, keyEdit, modelEdit);
            String u = urlEdit.getText().toString();
            String k = keyEdit.getText().toString();
            String m = modelEdit.getText().toString();
            testBtn.setEnabled(false);
            askBtn.setEnabled(false);
            outputView.setText("正在测试 API 连接…");
            NET.execute(() -> {
                try {
                    JSONArray msgs = new JSONArray().put(new JSONObject().put("role", "user").put("content", "请只回复 OK"));
                    String reply = callApi(u, k, m, msgs, 16);
                    UI.post(() -> {
                        testBtn.setEnabled(true);
                        askBtn.setEnabled(true);
                        outputView.setText("连接成功！模型回复：" + reply);
                    });
                } catch (Exception ex) {
                    UI.post(() -> {
                        testBtn.setEnabled(true);
                        askBtn.setEnabled(true);
                        outputView.setText("连接失败：" + ex.getMessage());
                    });
                }
            });
        });

        askBtn.setOnClickListener(v -> {
            savePrefs(prefs, urlEdit, keyEdit, modelEdit);
            String summary = result != null ? result.optString("summary", "") : "";
            if (summary.isEmpty()) {
                outputView.setText("请先导入并分析一份日志文件后再调用 AI 执笔。");
                return;
            }
            String u = urlEdit.getText().toString();
            String k = keyEdit.getText().toString();
            String m = modelEdit.getText().toString();
            int idx = Math.max(0, Math.min(presetSpinner.getSelectedItemPosition(), PRESET_PROMPTS.length - 1));
            String customQ = questionEdit.getText().toString().trim();
            String q = !customQ.isEmpty() ? customQ : (!PRESET_PROMPTS[idx].isEmpty() ? PRESET_PROMPTS[idx] : PRESET_PROMPTS[0]);

            testBtn.setEnabled(false);
            askBtn.setEnabled(false);
            outputView.setText("正在请求大模型撰写战史分析，请稍候…");
            NET.execute(() -> {
                try {
                    String trimmed = summary.length() > 16000 ? summary.substring(0, 16000) + "\n…（已截断）" : summary;
                    String sys = "你是一位精通历史模拟与《骑马与砍杀2》的资深史官与战略分析师。请严格忠实于给定战史数据，绝不编造不存在的人名、城池或数字，使用清晰 Markdown 输出。";
                    String user = "【分析需求】\n" + q + "\n\n【工具提炼的战史摘要】\n" + trimmed;
                    JSONArray msgs = new JSONArray()
                            .put(new JSONObject().put("role", "system").put("content", sys))
                            .put(new JSONObject().put("role", "user").put("content", user));
                    String reply = callApi(u, k, m, msgs, 2400);
                    UI.post(() -> {
                        testBtn.setEnabled(true);
                        askBtn.setEnabled(true);
                        outputView.setTypeface(Typeface.DEFAULT);
                        outputView.setText(reply.isEmpty() ? "（模型返回空内容）" : reply);
                    });
                } catch (Exception ex) {
                    UI.post(() -> {
                        testBtn.setEnabled(true);
                        askBtn.setEnabled(true);
                        outputView.setText("请求失败：" + ex.getMessage());
                    });
                }
            });
        });

        dialog.show();
    }

    private static void savePrefs(SharedPreferences prefs, EditText urlEdit, EditText keyEdit, EditText modelEdit) {
        prefs.edit()
                .putString("base_url", urlEdit.getText().toString().trim())
                .putString("api_key_obf", obfuscateKey(keyEdit.getText().toString()))
                .putString("model", modelEdit.getText().toString().trim())
                .apply();
    }
}
