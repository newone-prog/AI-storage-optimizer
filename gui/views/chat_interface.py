from PySide6.QtCore import Qt, Signal, QTimer, QSize, QPropertyAnimation, QEasingCurve
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QScrollArea,
    QFrame,
    QSizePolicy,
    QGraphicsOpacityEffect,
    QLineEdit,
)
from PySide6.QtGui import QFont

from gui.apple_widgets import (
    GlassCard,
    PrimaryButton,
    AppleButton,
    TransparentButton,
    Headline,
    Body,
    Caption1,
)
from gui.apple_icons import AppIcon, icon_label, icon_qicon
from gui.apple_theme import AppleColors, AppleSpacing, theme_manager


class ChatMessage(QWidget):
    """A widget representing a left/right aligned chat message bubble."""

    def __init__(self, text, is_user=True, parent=None):
        super().__init__(parent)
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(0, 4, 0, 4)

        self.bubble = QFrame()
        self.bubble.setObjectName("chatBubble")
        self.bubble_layout = QHBoxLayout(self.bubble)
        self.bubble_layout.setContentsMargins(16, 12, 16, 12)
        self.bubble_layout.setSpacing(12)

        icon_char = AppIcon.PEOPLE if is_user else AppIcon.ROBOT
        icon_w = icon_label(icon_char, size=24)

        self.label = Body(text)
        self.label.setWordWrap(True)
        self.label.setMinimumWidth(100)
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        c = AppleColors
        if is_user:
            self.main_layout.addStretch(1)
            self.bubble_layout.addWidget(self.label)
            self.bubble_layout.addWidget(icon_w)
            self.main_layout.addWidget(self.bubble, stretch=4)
            self.bubble.setStyleSheet(
                f"#chatBubble {{ background-color: {c.CHAT_USER_BG}; "
                f"border-radius: {AppleSpacing.RADIUS_MEDIUM}px; }}"
            )
        else:
            self.main_layout.addWidget(self.bubble, stretch=4)
            self.bubble_layout.addWidget(icon_w)
            self.bubble_layout.addWidget(self.label)
            self.main_layout.addStretch(1)
            self.bubble.setStyleSheet(
                f"#chatBubble {{ background-color: {c.CHAT_AI_BG}; "
                f"border-radius: {AppleSpacing.RADIUS_MEDIUM}px; "
                f"border: 1px solid {c.CHAT_AI_BORDER}; }}"
            )


class ActionCard(QWidget):
    """Shows an action confirmation card with an execute button."""

    actionRequested = Signal(str, dict)  # action_name, params

    def __init__(
        self, action_name: str, confirmation: str, params: dict = None, parent=None
    ):
        super().__init__(parent)
        self.action_name = action_name
        self.params = params or {}

        layout = QHBoxLayout(self)
        layout.setContentsMargins(60, 2, 20, 2)

        card = GlassCard()
        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(14, 10, 14, 10)
        card_layout.setSpacing(10)

        icon_w = icon_label(AppIcon.PLAY, size=18)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        title = Headline(confirmation)
        desc = Caption1(f"Action: {action_name}")
        desc.setStyleSheet(
            f"color: {AppleColors.DARK_TEXT_SECONDARY}; font-size: 11px;"
        )
        text_layout.addWidget(title)
        text_layout.addWidget(desc)

        self.exec_btn = PrimaryButton("Execute")
        self.exec_btn.setFixedSize(90, 32)
        self.exec_btn.clicked.connect(self._on_execute)

        card_layout.addWidget(icon_w)
        card_layout.addLayout(text_layout, stretch=1)
        card_layout.addWidget(self.exec_btn)

        layout.addWidget(card, stretch=1)

    def _on_execute(self):
        self.exec_btn.setEnabled(False)
        self.exec_btn.setText("Running...")
        self.actionRequested.emit(self.action_name, self.params)


class SuggestionBar(QWidget):
    """Horizontal row of clickable suggestion chips."""

    suggestionClicked = Signal(str)

    def __init__(self, suggestions: list, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(60, 0, 20, 0)
        layout.setSpacing(8)

        c = AppleColors
        for text in suggestions[:4]:  # Max 4 suggestions
            btn = AppleButton(text)
            btn.setFixedHeight(30)
            btn.setStyleSheet(
                f"QPushButton {{ font-size: 12px; padding: 4px 12px; "
                f"border-radius: {AppleSpacing.RADIUS_PILL}px; "
                f"background-color: rgba(0, 122, 255, 0.10); "
                f"border: 1px solid rgba(0, 122, 255, 0.25); "
                f"color: {c.TEAL_DARK}; }} "
                f"QPushButton:hover {{ background-color: rgba(0, 122, 255, 0.20); }}"
            )
            btn.clicked.connect(lambda checked, t=text: self.suggestionClicked.emit(t))
            layout.addWidget(btn)

        layout.addStretch(1)


class FeedbackBar(QWidget):
    """Thumbs up / thumbs down feedback widget shown below AI messages."""

    feedbackGiven = Signal(str, int)  # interaction_id, rating (+1 or -1)

    def __init__(self, interaction_id: str, parent=None):
        super().__init__(parent)
        self.interaction_id = interaction_id
        self._given = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(60, 0, 20, 0)
        layout.setSpacing(6)

        c = AppleColors
        self.label = Caption1("Was this helpful?")
        self.label.setStyleSheet(f"color: {c.DARK_TEXT_SECONDARY}; font-size: 11px;")

        btn_style = (
            f"QPushButton {{ font-size: 14px; padding: 2px 8px; "
            f"border-radius: {AppleSpacing.RADIUS_SMALL}px; "
            f"background-color: transparent; "
            f"border: 1px solid {c.DARK_TEXT_TERTIARY}; "
            f"color: {c.DARK_TEXT_SECONDARY}; min-width: 32px; }} "
            f"QPushButton:hover {{ background-color: rgba(0, 122, 255, 0.12); "
            f"border-color: {c.TEAL_DARK}; }}"
        )
        btn_active_up = (
            f"QPushButton {{ font-size: 14px; padding: 2px 8px; "
            f"border-radius: {AppleSpacing.RADIUS_SMALL}px; "
            f"background-color: rgba(48, 209, 88, 0.15); "
            f"border: 1px solid rgba(48, 209, 88, 0.4); "
            f"color: {c.GREEN_DARK}; min-width: 32px; }}"
        )
        btn_active_down = (
            f"QPushButton {{ font-size: 14px; padding: 2px 8px; "
            f"border-radius: {AppleSpacing.RADIUS_SMALL}px; "
            f"background-color: rgba(255, 69, 58, 0.15); "
            f"border: 1px solid rgba(255, 69, 58, 0.4); "
            f"color: {c.RED_DARK}; min-width: 32px; }}"
        )

        self.up_btn = AppleButton("\u25b2")  # Up triangle
        self.up_btn.setFixedSize(36, 28)
        self.up_btn.setStyleSheet(btn_style)
        self.up_btn.setToolTip("Helpful")
        self.up_btn.clicked.connect(lambda: self._on_feedback(1, btn_active_up))

        self.down_btn = AppleButton("\u25bc")  # Down triangle
        self.down_btn.setFixedSize(36, 28)
        self.down_btn.setStyleSheet(btn_style)
        self.down_btn.setToolTip("Not helpful")
        self.down_btn.clicked.connect(lambda: self._on_feedback(-1, btn_active_down))

        layout.addWidget(self.label)
        layout.addWidget(self.up_btn)
        layout.addWidget(self.down_btn)
        layout.addStretch(1)

        self._btn_active_up = btn_active_up
        self._btn_active_down = btn_active_down
        self._btn_disabled = (
            f"QPushButton {{ font-size: 14px; padding: 2px 8px; "
            f"border-radius: {AppleSpacing.RADIUS_SMALL}px; "
            f"background-color: transparent; "
            f"border: 1px solid transparent; "
            f"color: {c.DARK_TEXT_TERTIARY}; min-width: 32px; }}"
        )

    def _on_feedback(self, rating: int, active_style: str):
        if self._given:
            return
        self._given = True
        self.feedbackGiven.emit(self.interaction_id, rating)

        if rating > 0:
            self.up_btn.setStyleSheet(active_style)
            self.down_btn.setStyleSheet(self._btn_disabled)
            self.label.setText("Thanks for the feedback!")
        else:
            self.down_btn.setStyleSheet(active_style)
            self.up_btn.setStyleSheet(self._btn_disabled)
            self.label.setText("I'll try to do better.")

        self.up_btn.setEnabled(False)
        self.down_btn.setEnabled(False)


class TypingIndicator(QWidget):
    """Animated typing dots showing the AI is thinking."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(60, 4, 20, 4)

        frame = QFrame()
        frame.setObjectName("typingFrame")
        frame.setStyleSheet(
            f"#typingFrame {{ background-color: {AppleColors.CHAT_AI_BG}; "
            f"border-radius: {AppleSpacing.RADIUS_MEDIUM}px; "
            f"border: 1px solid {AppleColors.CHAT_AI_BORDER}; }}"
        )
        frame_layout = QHBoxLayout(frame)
        frame_layout.setContentsMargins(16, 10, 16, 10)
        frame_layout.setSpacing(8)

        icon_w = icon_label(AppIcon.ROBOT, size=20)
        frame_layout.addWidget(icon_w)

        self.dots_label = Caption1("Thinking...")
        self.dots_label.setStyleSheet(
            f"color: {AppleColors.TEAL_DARK}; font-style: italic;"
        )
        frame_layout.addWidget(self.dots_label)
        frame_layout.addStretch(1)

        layout.addWidget(frame, stretch=3)
        layout.addStretch(2)

        # Animate the dots
        self._dot_state = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate_dots)
        self._timer.start(400)

    def _animate_dots(self):
        states = [
            "Thinking.",
            "Thinking..",
            "Thinking...",
            "Analyzing...",
            "Reasoning...",
        ]
        self._dot_state = (self._dot_state + 1) % len(states)
        self.dots_label.setText(states[self._dot_state])


class ChatInterface(QWidget):
    """
    AI System Co-Pilot Interface — Enhanced conversational UI.
    Handles message history, typing indicators, suggestion chips,
    action cards, and query dispatching.
    """

    sendQuery = Signal(str)
    executeAction = Signal(str, dict)  # action_name, params
    feedbackGiven = Signal(str, int)  # interaction_id, rating (+1 or -1)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._typing_indicator = None
        self._suggestion_bar = None
        self._init_ui()

    def _init_ui(self):
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN_COMPACT,
            AppleSpacing.PAGE_MARGIN,
            AppleSpacing.PAGE_MARGIN_COMPACT,
        )
        self.layout.setSpacing(AppleSpacing.ELEMENT_GAP)

        # Header
        header = QHBoxLayout()
        header_text = QVBoxLayout()
        header_text.setSpacing(4)

        title_row = QHBoxLayout()
        title_icon = icon_label(AppIcon.ROBOT, size=24)
        title_label = Headline("AI System Co-Pilot")
        title_row.addWidget(title_icon)
        title_row.addWidget(title_label)
        title_row.addStretch(1)

        # Status badge
        self.status_badge = Caption1("Online")
        self.status_badge.setStyleSheet(
            f"color: {AppleColors.GREEN_DARK}; font-weight: bold; font-size: 11px; "
            f"padding: 2px 8px; background-color: rgba(48, 209, 88, 0.12); "
            f"border-radius: {AppleSpacing.RADIUS_SMALL}px;"
        )
        title_row.addWidget(self.status_badge)

        header_text.addLayout(title_row)

        desc = Caption1(
            "Ask anything about your storage, system health, or request intelligent optimizations. "
            "I can execute actions, navigate the app, search the web, and give data-driven advice."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {AppleColors.DARK_TEXT_SECONDARY};")
        header_text.addWidget(desc)

        header.addLayout(header_text)
        self.layout.addLayout(header)

        # Chat area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setStyleSheet(
            "QScrollArea { border: none; background: transparent; }"
        )

        self.chat_container = QWidget()
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setContentsMargins(0, 0, 0, 0)
        self.chat_layout.setSpacing(6)
        self.chat_layout.addStretch(1)
        self.scroll_area.setWidget(self.chat_container)
        self.layout.addWidget(self.scroll_area, stretch=1)

        # Quick Actions Row
        quick_row = QHBoxLayout()
        quick_row.setSpacing(8)

        quick_actions = [
            ("Scan Storage", AppIcon.SEARCH, "Scan my storage"),
            ("Disk Usage", AppIcon.PIE, "Show disk usage"),
            ("System Info", AppIcon.INFO, "Show system info"),
            ("Get Advice", AppIcon.ROBOT, "Give me optimization advice"),
        ]
        for label, icon_char, query in quick_actions:
            btn = TransparentButton(label, icon=icon_qicon(icon_char, 16))
            btn.setFixedHeight(32)
            btn.clicked.connect(lambda checked, q=query: self._send_quick(q))
            quick_row.addWidget(btn)

        quick_row.addStretch(1)
        self.layout.addLayout(quick_row)

        # Input area
        self.input_card = GlassCard()
        input_layout = QHBoxLayout(self.input_card)
        input_layout.setContentsMargins(14, 12, 14, 12)
        input_layout.setSpacing(10)

        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText(
            "Ask me anything... (e.g. 'Why is my disk full?', 'Clean my storage', 'Show system info')"
        )
        self.chat_input.setFixedHeight(42)
        self.chat_input.returnPressed.connect(self._on_send)

        self.send_btn = PrimaryButton("Send", icon=icon_qicon(AppIcon.SEND, 16))
        self.send_btn.setFixedHeight(42)
        self.send_btn.setFixedWidth(100)
        self.send_btn.clicked.connect(self._on_send)

        input_layout.addWidget(self.chat_input, stretch=1)
        input_layout.addWidget(self.send_btn)
        self.layout.addWidget(self.input_card)

        self.setObjectName("chatInterface")

        # Initial welcome message with suggestions
        self.add_message(
            "Hello! I'm your **AI System Co-Pilot**. I can scan your storage, "
            "clean junk files, check system health, explain AI recommendations, "
            "predict growth trends, search the web, and much more.\n\n"
            "I also **learn and improve** from every conversation — "
            "use the thumbs up/down buttons to help me get smarter!\n\n"
            "Try asking me anything, or use the quick actions below!",
            is_user=False,
            suggestions=["Scan my storage", "Why is my disk full?", "What can you do?"],
        )

    def _send_quick(self, query: str):
        """Send a quick action query."""
        self.chat_input.setText(query)
        self._on_send()

    def _on_send(self):
        text = self.chat_input.text().strip()
        if text:
            # Remove old suggestions
            self._remove_suggestions()
            self.add_message(text, is_user=True)
            self.chat_input.clear()
            self.show_typing()
            self.sendQuery.emit(text)

    def add_message(
        self, text, is_user=True, suggestions=None, action=None, interaction_id=None
    ):
        """Add a message bubble, optional suggestion chips, action card, and feedback bar."""
        msg = ChatMessage(text, is_user)

        # Insert before the last stretch
        count = self.chat_layout.count()
        self.chat_layout.insertWidget(count - 1, msg)

        # If this is an AI response, add action card, feedback bar, and suggestion chips
        if not is_user:
            if action:
                action_card = ActionCard(
                    action.action, action.confirmation, action.params
                )
                action_card.actionRequested.connect(self._on_action_execute)
                count = self.chat_layout.count()
                self.chat_layout.insertWidget(count - 1, action_card)

            # Feedback bar (only if we have an interaction_id to track)
            if interaction_id:
                feedback_bar = FeedbackBar(interaction_id)
                feedback_bar.feedbackGiven.connect(self._on_feedback)
                count = self.chat_layout.count()
                self.chat_layout.insertWidget(count - 1, feedback_bar)

            if suggestions:
                self._remove_suggestions()
                self._suggestion_bar = SuggestionBar(suggestions)
                self._suggestion_bar.suggestionClicked.connect(
                    self._on_suggestion_click
                )
                count = self.chat_layout.count()
                self.chat_layout.insertWidget(count - 1, self._suggestion_bar)

        self._scroll_to_bottom()

    def show_typing(self):
        """Show the typing indicator."""
        self.hide_typing()
        self._typing_indicator = TypingIndicator()
        count = self.chat_layout.count()
        self.chat_layout.insertWidget(count - 1, self._typing_indicator)
        self.send_btn.setEnabled(False)
        self.status_badge.setText("Thinking...")
        self.status_badge.setStyleSheet(
            f"color: {AppleColors.TEAL_DARK}; font-weight: bold; font-size: 11px; "
            f"padding: 2px 8px; background-color: rgba(100, 210, 255, 0.12); "
            f"border-radius: {AppleSpacing.RADIUS_SMALL}px;"
        )
        self._scroll_to_bottom()

    def hide_typing(self):
        """Remove the typing indicator."""
        if self._typing_indicator:
            self._typing_indicator.setParent(None)
            self._typing_indicator.deleteLater()
            self._typing_indicator = None
        self.send_btn.setEnabled(True)
        self.status_badge.setText("Online")
        self.status_badge.setStyleSheet(
            f"color: {AppleColors.GREEN_DARK}; font-weight: bold; font-size: 11px; "
            f"padding: 2px 8px; background-color: rgba(48, 209, 88, 0.12); "
            f"border-radius: {AppleSpacing.RADIUS_SMALL}px;"
        )

    def _remove_suggestions(self):
        """Remove old suggestion bar."""
        if self._suggestion_bar:
            self._suggestion_bar.setParent(None)
            self._suggestion_bar.deleteLater()
            self._suggestion_bar = None

    def _on_suggestion_click(self, text: str):
        """Handle click on a suggestion chip."""
        self._remove_suggestions()
        self.chat_input.setText(text)
        self._on_send()

    def _on_action_execute(self, action_name: str, params: dict):
        """Handle action card button click."""
        self.executeAction.emit(action_name, params)

    def _on_feedback(self, interaction_id: str, rating: int):
        """Handle feedback from the FeedbackBar — forward to main app."""
        self.feedbackGiven.emit(interaction_id, rating)

    def _scroll_to_bottom(self):
        """Scroll to bottom after geometry recalculates."""
        from PySide6.QtWidgets import QApplication

        QApplication.processEvents()
        self.scroll_area.verticalScrollBar().setValue(
            self.scroll_area.verticalScrollBar().maximum()
        )
