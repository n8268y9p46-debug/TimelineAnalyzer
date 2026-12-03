package org.hullcity.timeline_analyzer;

import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.BaseAdapter;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.TextView;

import org.json.JSONArray;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import java.util.function.Function;

final class DesktopTable extends HorizontalScrollView {
    private final int[] widths;
    private final JSONArray headers;
    private final Function<String, String> translate;
    private final List<JSONArray> source = new ArrayList<>();
    private final List<JSONArray> visible = new ArrayList<>();
    private final LinearLayout heading;
    private final Rows adapter;
    private int sort = -1;
    private boolean descending;
    private String query = "";

    DesktopTable(MainActivity context, JSONArray headers, JSONArray rows, int[] widths,
                 Function<String, String> translate, Consumer<JSONArray> open) {
        super(context);
        this.headers = headers;
        this.widths = widths;
        this.translate = translate;
        setFillViewport(true);
        setScrollbarFadingEnabled(false);
        setBackgroundColor(Color.WHITE);

        int width = 0;
        for (int fieldWidth : widths) width += dp(fieldWidth);
        LinearLayout table = new LinearLayout(context);
        table.setOrientation(LinearLayout.VERTICAL);
        addView(table, new LayoutParams(width, LayoutParams.MATCH_PARENT));
        heading = cells(true);
        table.addView(heading, new LinearLayout.LayoutParams(
                LayoutParams.MATCH_PARENT, dp(42)));

        ListView list = new ListView(context);
        list.setBackgroundColor(Color.WHITE);
        list.setDividerHeight(0);
        adapter = new Rows();
        list.setAdapter(adapter);
        list.setOnItemClickListener((parent, row, position, id) -> open.accept(visible.get(position)));
        table.addView(list, new LinearLayout.LayoutParams(LayoutParams.MATCH_PARENT, 0, 1));
        for (int index = 0; index < rows.length(); index++) source.add(rows.optJSONArray(index));
        refresh();
    }

    void filter(String text) {
        query = text.trim().toLowerCase(java.util.Locale.ROOT);
        refresh();
    }

    private void refresh() {
        visible.clear();
        for (JSONArray row : source) {
            if (query.isEmpty() || row.optString(0).toLowerCase(java.util.Locale.ROOT).contains(query)
                    || row.optString(1).toLowerCase(java.util.Locale.ROOT).contains(query)) visible.add(row);
        }
        if (sort >= 0) {
            visible.sort((left, right) -> {
                int comparison = compare(left.optString(sort), right.optString(sort));
                return descending ? -comparison : comparison;
            });
        }
        for (int index = 0; index < widths.length; index++) {
            String indicator = sort == index ? (descending ? " ▼" : " ▲") : "";
            ((TextView) heading.getChildAt(index)).setText(translate.apply(headers.optString(index)) + indicator);
        }
        adapter.notifyDataSetChanged();
    }

    private static int compare(String left, String right) {
        Double first = number(left);
        Double second = number(right);
        if (first != null && second != null) return Double.compare(first, second);
        if (first != null || second != null) return first != null ? -1 : 1;
        return left.compareToIgnoreCase(right);
    }

    private static Double number(String value) {
        try {
            return Double.valueOf(value.replace("%", "").replace(",", ""));
        } catch (NumberFormatException ignored) {
            return null;
        }
    }

    private LinearLayout cells(boolean header) {
        LinearLayout row = new LinearLayout(getContext());
        row.setMinimumHeight(dp(40));
        for (int index = 0; index < widths.length; index++) {
            TextView text = new TextView(getContext());
            text.setTextColor(0xff202020);
            text.setTextSize(13);
            text.setSingleLine(true);
            text.setEllipsize(TextUtils.TruncateAt.END);
            text.setGravity(Gravity.CENTER_VERTICAL);
            text.setPadding(dp(7), 0, dp(5), 0);
            row.addView(text, new LinearLayout.LayoutParams(dp(widths[index]), LayoutParams.MATCH_PARENT));
            if (header) {
                GradientDrawable cell = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                        new int[]{0xfffcfcfc, 0xffe9e9e9});
                cell.setStroke(dp(1), 0xffd5d5d5);
                text.setBackground(cell);
                text.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
                final int column = index;
                text.setOnClickListener(view -> {
                    descending = sort == column && !descending;
                    sort = column;
                    refresh();
                });
            }
        }
        return row;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private final class Rows extends BaseAdapter {
        @Override public int getCount() { return visible.size(); }
        @Override public JSONArray getItem(int index) { return visible.get(index); }
        @Override public long getItemId(int index) { return index; }

        @Override public View getView(int index, View recycled, ViewGroup parent) {
            LinearLayout row = recycled == null ? cells(false) : (LinearLayout) recycled;
            row.setLayoutParams(new ListView.LayoutParams(LayoutParams.MATCH_PARENT, dp(40)));
            JSONArray values = getItem(index);
            for (int field = 0; field < widths.length; field++) {
                ((TextView) row.getChildAt(field)).setText(values.optString(field, ""));
            }
            return row;
        }
    }
}
