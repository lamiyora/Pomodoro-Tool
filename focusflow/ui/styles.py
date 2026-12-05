APP_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #F8FAFC;
    color: #0F172A;
    font-family: "Microsoft JhengHei", "Segoe UI", sans-serif;
    font-size: 13px;
}

QFrame#Sidebar {
    background-color: #0F172A;
    border-right: 1px solid #1E293B;
}

QLabel#AppTitle {
    color: #F8FAFC;
    font-size: 19px;
    font-weight: bold;
    background: transparent;
}

QLabel#AppSubtitle {
    color: #94A3B8;
    font-size: 11px;
    background: transparent;
}

QPushButton#NavButton {
    background-color: transparent;
    color: #CBD5E1;
    text-align: left;
    padding: 11px 16px;
    border: none;
    border-radius: 8px;
    font-size: 14px;
    font-weight: 500;
}

QPushButton#NavButton:hover {
    background-color: #1E293B;
    color: #FFFFFF;
}

QPushButton#NavButton[active="true"] {
    background-color: #2563EB;
    color: #FFFFFF;
    font-weight: bold;
}

QFrame#Card {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
}

QLabel#SectionTitle {
    font-size: 17px;
    font-weight: bold;
    color: #0F172A;
    background: transparent;
}

QLabel#CardTitle {
    font-size: 14px;
    font-weight: bold;
    color: #1E293B;
    background: transparent;
}

QLabel#MutedText {
    color: #64748B;
    background: transparent;
}

QLabel#TimerClock {
    font-size: 56px;
    font-weight: bold;
    color: #0F172A;
    background: transparent;
}

QLabel#MetricValue {
    font-size: 24px;
    font-weight: bold;
    color: #2563EB;
    background: transparent;
}

QPushButton {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 7px;
    padding: 7px 14px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #F1F5F9;
    border-color: #94A3B8;
}

QPushButton:disabled {
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}

QPushButton#PrimaryButton {
    background-color: #2563EB;
    color: #FFFFFF;
    border: none;
    font-weight: bold;
}

QPushButton#PrimaryButton:hover {
    background-color: #1D4ED8;
}

QPushButton#SuccessButton {
    background-color: #10B981;
    color: #FFFFFF;
    border: none;
    font-weight: bold;
}

QPushButton#SuccessButton:hover {
    background-color: #059669;
}

QPushButton#DangerButton {
    background-color: #EF4444;
    color: #FFFFFF;
    border: none;
    font-weight: bold;
}

QPushButton#DangerButton:hover {
    background-color: #DC2626;
}

QPushButton#ModeChip {
    background-color: #F1F5F9;
    color: #475569;
    border: 1px solid transparent;
    border-radius: 15px;
    padding: 5px 14px;
    font-size: 12px;
}

QPushButton#ModeChip[selected="true"] {
    background-color: #DBEAFE;
    color: #1D4ED8;
    border: 1px solid #93C5FD;
    font-weight: bold;
}

QLineEdit, QTextEdit, QComboBox, QSpinBox, QDateEdit {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 10px;
}

QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus {
    border: 1px solid #2563EB;
}

QDateEdit:disabled {
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}

QCheckBox {
    background: transparent;
    spacing: 8px;
    color: #0F172A;
    font-weight: 500;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 2px solid #64748B;
    background-color: #FFFFFF;
}

QCheckBox::indicator:hover {
    border: 2px solid #2563EB;
    background-color: #EFF6FF;
}

QCheckBox::indicator:checked {
    border: 2px solid #1D4ED8;
    background-color: #2563EB;
    image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'><path fill='none' stroke='white' stroke-width='2.6' stroke-linecap='round' stroke-linejoin='round' d='M3.2 8.4l3.1 3.1 6.5-6.8'/></svg>");
}

QCheckBox::indicator:checked:hover {
    border: 2px solid #1E40AF;
    background-color: #1D4ED8;
}

QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    gridline-color: #F1F5F9;
    outline: 0;
}

QTableWidget::item {
    padding: 6px 8px;
}

QTableWidget::item:hover {
    background-color: #F1F5F9;
}

QTableWidget::item:selected,
QTableWidget::item:selected:active,
QTableWidget::item:selected:!active {
    background-color: #DBEAFE;
    color: #1E3A8A;
}

QHeaderView::section {
    background-color: #F8FAFC;
    color: #475569;
    font-weight: bold;
    border: none;
    border-bottom: 1px solid #E2E8F0;
    padding: 8px;
}

QProgressBar {
    border: none;
    background-color: #E2E8F0;
    border-radius: 4px;
    height: 8px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: #2563EB;
    border-radius: 4px;
}
"""