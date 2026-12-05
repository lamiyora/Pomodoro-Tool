from __future__ import annotations

import matplotlib
from matplotlib import font_manager
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

matplotlib.use("QtAgg")


def _configure_cjk_font() -> None:
    """自動選擇 Windows 內建繁體中文字型，避免純淨環境缺字型警告或亂碼。"""
    preferred_fonts = [
        "Microsoft JhengHei",
        "Microsoft YaHei",
        "SimHei",
        "PMingLiU",
        "Noto Sans CJK TC",
        "DejaVu Sans",
    ]
    available = {f.name for f in font_manager.fontManager.ttflist}
    chosen = [name for name in preferred_fonts if name in available]
    if chosen:
        matplotlib.rcParams["font.sans-serif"] = chosen + ["sans-serif"]
    matplotlib.rcParams["axes.unicode_minus"] = False


_configure_cjk_font()


class AnalyticsChartWidget(QWidget):
    """嵌入式 Matplotlib 雙圖表分析元件（每日專注長條圖 + 分類佔比圓餅圖）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.figure = Figure(figsize=(9.5, 4.2), dpi=100, facecolor="#FFFFFF")
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.canvas)

    def update_charts(
        self,
        daily_data: list[tuple[str, float]],
        category_data: list[tuple[str, float]],
    ) -> None:
        self.figure.clear()
        ax1 = self.figure.add_subplot(1, 2, 1)
        ax2 = self.figure.add_subplot(1, 2, 2)

        # 左圖：每日專注分鐘數趨勢
        labels = [d[0] for d in daily_data]
        values = [d[1] for d in daily_data]
        bars = ax1.bar(labels, values, color="#2563EB", width=0.58, zorder=3)
        ax1.set_title("每日有效專注時長（分鐘）", fontsize=11, fontweight="bold", color="#1E293B", pad=12)
        ax1.set_ylabel("分鐘", fontsize=9, color="#475569")
        ax1.grid(axis="y", linestyle="--", alpha=0.45, color="#CBD5E1", zorder=0)
        ax1.spines["top"].set_visible(False)
        ax1.spines["right"].set_visible(False)
        ax1.spines["left"].set_color("#CBD5E1")
        ax1.spines["bottom"].set_color("#CBD5E1")

        step = max(1, len(labels) // 7)
        for idx, tick_label in enumerate(ax1.get_xticklabels()):
            if idx % step != 0 and idx != len(labels) - 1:
                tick_label.set_visible(False)
            tick_label.set_fontsize(8.5)
            tick_label.set_color("#475569")

        max_val = max(values) if values else 0
        ax1.set_ylim(0, max(30, max_val * 1.22))
        for bar, val in zip(bars, values):
            if val > 0:
                ax1.text(
                    bar.get_x() + bar.get_width() / 2,
                    val + max(1.0, max_val * 0.02),
                    f"{int(round(val))}",
                    ha="center",
                    va="bottom",
                    fontsize=8,
                    color="#1E293B",
                )

        # 右圖：任務分類專注分佈
        ax2.set_title("近 30 日任務分類專注分佈", fontsize=11, fontweight="bold", color="#1E293B", pad=12)
        if category_data:
            cat_labels = [c[0] for c in category_data]
            cat_values = [c[1] for c in category_data]
            palette = ["#2563EB", "#10B981", "#F59E0B", "#8B5CF6", "#EC4899", "#06B6D4", "#64748B"]
            colors = [palette[i % len(palette)] for i in range(len(cat_labels))]
            wedges, texts, autotexts = ax2.pie(
                cat_values,
                labels=cat_labels,
                autopct="%1.1f%%",
                startangle=140,
                colors=colors,
                pctdistance=0.75,
                wedgeprops={"width": 0.45, "edgecolor": "white", "linewidth": 2},
                textprops={"fontsize": 9, "color": "#334155"},
            )
            for auto in autotexts:
                auto.set_fontsize(8)
                auto.set_color("#0F172A")
        else:
            ax2.text(
                0.5,
                0.5,
                "尚無專注統計資料\n完成一次專注後將自動顯示",
                ha="center",
                va="center",
                fontsize=10,
                color="#94A3B8",
            )
            ax2.axis("off")

        self.figure.tight_layout(pad=2.0)
        self.canvas.draw()