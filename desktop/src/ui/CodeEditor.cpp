#include "ui/CodeEditor.h"

#include "projects/ProjectManager.h"

#include <QAbstractItemView>
#include <QApplication>
#include <QCompleter>
#include <QFontDatabase>
#include <QEnterEvent>
#include <QHBoxLayout>
#include <QHelpEvent>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QMouseEvent>
#include <QPalette>
#include <QPainter>
#include <QScrollBar>
#include <QStringListModel>
#include <QSyntaxHighlighter>
#include <QTextBlock>
#include <QTextDocument>
#include <QTextLayout>
#include <QToolButton>

#include <algorithm>

namespace quanta::desktop {

namespace {

struct HighlightRule
{
    QRegularExpression pattern;
    QTextCharFormat format;
};

QStringList pythonKeywords()
{
    return {QStringLiteral("def"), QStringLiteral("class"), QStringLiteral("return"),
            QStringLiteral("if"), QStringLiteral("elif"), QStringLiteral("else"),
            QStringLiteral("for"), QStringLiteral("while"), QStringLiteral("in"),
            QStringLiteral("not"), QStringLiteral("and"), QStringLiteral("or"),
            QStringLiteral("import"), QStringLiteral("from"), QStringLiteral("as"),
            QStringLiteral("try"), QStringLiteral("except"), QStringLiteral("finally"),
            QStringLiteral("with"), QStringLiteral("lambda"), QStringLiteral("yield"),
            QStringLiteral("pass"), QStringLiteral("break"), QStringLiteral("continue"),
            QStringLiteral("raise"), QStringLiteral("assert"), QStringLiteral("global"),
            QStringLiteral("nonlocal"), QStringLiteral("del"), QStringLiteral("is"),
            QStringLiteral("None"), QStringLiteral("True"), QStringLiteral("False"),
            QStringLiteral("async"), QStringLiteral("await")};
}

QStringList cppKeywords()
{
    return {QStringLiteral("auto"), QStringLiteral("bool"), QStringLiteral("break"),
            QStringLiteral("case"), QStringLiteral("catch"), QStringLiteral("char"),
            QStringLiteral("class"), QStringLiteral("const"), QStringLiteral("constexpr"),
            QStringLiteral("continue"), QStringLiteral("default"), QStringLiteral("delete"),
            QStringLiteral("do"), QStringLiteral("double"), QStringLiteral("else"),
            QStringLiteral("enum"), QStringLiteral("explicit"), QStringLiteral("extern"),
            QStringLiteral("false"), QStringLiteral("float"), QStringLiteral("for"),
            QStringLiteral("friend"), QStringLiteral("if"), QStringLiteral("inline"),
            QStringLiteral("int"), QStringLiteral("long"), QStringLiteral("namespace"),
            QStringLiteral("new"), QStringLiteral("noexcept"), QStringLiteral("nullptr"),
            QStringLiteral("operator"), QStringLiteral("private"), QStringLiteral("protected"),
            QStringLiteral("public"), QStringLiteral("return"), QStringLiteral("short"),
            QStringLiteral("signed"), QStringLiteral("sizeof"), QStringLiteral("static"),
            QStringLiteral("struct"), QStringLiteral("switch"), QStringLiteral("template"),
            QStringLiteral("this"), QStringLiteral("throw"), QStringLiteral("true"),
            QStringLiteral("try"), QStringLiteral("typedef"), QStringLiteral("typename"),
            QStringLiteral("union"), QStringLiteral("unsigned"), QStringLiteral("using"),
            QStringLiteral("virtual"), QStringLiteral("void"), QStringLiteral("volatile"),
            QStringLiteral("while"), QStringLiteral("include"), QStringLiteral("define"),
            QStringLiteral("pragma"), QStringLiteral("std"), QStringLiteral("NULL")};
}

} // namespace

class CodeHighlighter : public QSyntaxHighlighter
{
public:
    explicit CodeHighlighter(QTextDocument* document)
        : QSyntaxHighlighter(document)
    {
    }

    void setLanguage(const QString& language)
    {
        m_language = language;
        rebuild();
    }

protected:
    void highlightBlock(const QString& text) override
    {
        for (const HighlightRule& rule : m_rules) {
            auto iterator = rule.pattern.globalMatch(text);
            while (iterator.hasNext()) {
                const QRegularExpressionMatch match = iterator.next();
                setFormat(match.capturedStart(), match.capturedLength(), rule.format);
            }
        }
        if (m_commentFormat.isValid()) {
            if (previousBlockState() == 1) {
                const int end = text.indexOf(QStringLiteral("*/"));
                if (end < 0) {
                    setFormat(0, text.length(), m_commentFormat);
                    setCurrentBlockState(1);
                    return;
                }
                setFormat(0, end + 2, m_commentFormat);
            }
            int start = 0;
            while (true) {
                const int begin = text.indexOf(QStringLiteral("/*"), start);
                if (begin < 0)
                    break;
                const int end = text.indexOf(QStringLiteral("*/"), begin + 2);
                if (end < 0) {
                    setFormat(begin, text.length() - begin, m_commentFormat);
                    setCurrentBlockState(1);
                    break;
                }
                setFormat(begin, end - begin + 2, m_commentFormat);
                start = end + 2;
            }
        }
    }

private:
    void rebuild()
    {
        m_rules.clear();
        m_commentFormat = QTextCharFormat();
        QTextCharFormat keyword;
        QFont bold = QFont();
        bold.setWeight(QFont::DemiBold);
        keyword.setFontWeight(QFont::DemiBold);
        keyword.setForeground(QColor(QStringLiteral("#7aa2f7")));
        QTextCharFormat type;
        type.setForeground(QColor(QStringLiteral("#2ac3de")));
        QTextCharFormat string;
        string.setForeground(QColor(QStringLiteral("#9ece6a")));
        QTextCharFormat comment;
        comment.setForeground(QColor(QStringLiteral("#7f8b93")));
        comment.setFontItalic(true);
        QTextCharFormat number;
        number.setForeground(QColor(QStringLiteral("#ff9e64")));
        QTextCharFormat function;
        function.setForeground(QColor(QStringLiteral("#e0af68")));
        QTextCharFormat decorator;
        decorator.setForeground(QColor(QStringLiteral("#bb9af7")));
        m_commentFormat = comment;

        const QStringList keywords = m_language == QLatin1String("python") ? pythonKeywords()
                                                                         : cppKeywords();
        for (const QString& word : keywords) {
            m_rules.append({QRegularExpression(QStringLiteral("\\b%1\\b").arg(QRegularExpression::escape(word))),
                            keyword});
        }
        m_rules.append({QRegularExpression(QStringLiteral("\\b\\d+(\\.\\d+)?\\b")), number});
        m_rules.append({QRegularExpression(QStringLiteral("\"(?:[^\"\\\\]|\\\\.)*\"")), string});
        m_rules.append({QRegularExpression(QStringLiteral("'(?:[^'\\\\]|\\\\.)*'")), string});
        m_rules.append({QRegularExpression(QStringLiteral("\\b[A-Za-z_][A-Za-z0-9_]*(?=\\()")), function});
        if (m_language == QLatin1String("python")) {
            m_rules.append({QRegularExpression(QStringLiteral("#[^\n]*")), comment});
            m_rules.append({QRegularExpression(QStringLiteral("^\\s*@[A-Za-z_][A-Za-z0-9_.]*")), decorator});
        } else {
            m_rules.append({QRegularExpression(QStringLiteral("//[^\n]*")), comment});
            m_rules.append({QRegularExpression(QStringLiteral("^\\s*#\\s*[a-z]+")), decorator});
            m_rules.append({QRegularExpression(QStringLiteral("\\b(std|size_t|uint\\d+_t|int\\d+_t)\\b")), type});
        }
    }

    QString m_language;
    QVector<HighlightRule> m_rules;
    QTextCharFormat m_commentFormat;
};

class LineNumberWidget : public QWidget
{
public:
    explicit LineNumberWidget(CodeEditor* editor)
        : QWidget(editor)
        , m_editor(editor)
    {
    }
    QSize sizeHint() const override { return QSize(m_editor->lineNumberAreaWidth(), 0); }

protected:
    void paintEvent(QPaintEvent* event) override { m_editor->paintLineNumbers(event); }
    void mousePressEvent(QMouseEvent* event) override
    {
        QWidget::mousePressEvent(event);
        m_editor->setFocus();
    }

private:
    CodeEditor* m_editor;
};

class Minimap : public QWidget
{
public:
    explicit Minimap(CodeEditor* editor)
        : QWidget(editor)
        , m_editor(editor)
    {
        setAttribute(Qt::WA_TransparentForMouseEvents);
        setFixedWidth(72);
    }

protected:
    void paintEvent(QPaintEvent*) override
    {
        QPainter painter(this);
        painter.setRenderHint(QPainter::Antialiasing);
        const QTextDocument* document = m_editor->document();
        if (!document)
            return;
        QColor lineColor = QApplication::palette().color(QPalette::PlaceholderText);
        lineColor.setAlpha(80);
        painter.setPen(QPen(lineColor, 1));
        const int blocks = document->blockCount();
        if (blocks == 0)
            return;
        const double scale = qMin(1.0, static_cast<double>(height()) / qMax(1, blocks * 4));
        for (int index = 0; index < blocks; ++index) {
            if (index * 4 * scale > height())
                break;
            const QTextBlock block = document->findBlockByNumber(index);
            const QString text = block.text().trimmed();
            if (text.isEmpty())
                continue;
            const int length = qMin(static_cast<int>(text.length()) * 2,
                                    static_cast<int>(width() - 8));
            const int y = static_cast<int>(index * 4 * scale);
            painter.drawLine(4, y, 4 + length, y);
        }
        const double viewportTop = m_editor->verticalScrollBar()->value();
        const double ratio = static_cast<double>(viewportTop) / qMax(1, blocks);
        const int viewportHeight = qMax(20, static_cast<int>(height() * 0.18));
        QColor viewport = QApplication::palette().color(QPalette::Highlight);
        viewport.setAlpha(38);
        painter.fillRect(QRect(0, static_cast<int>(ratio * height()), width(), viewportHeight), viewport);
    }

private:
    CodeEditor* m_editor;
};

CodeEditor::CodeEditor(QWidget* parent)
    : QPlainTextEdit(parent)
{
    setLineWrapMode(QPlainTextEdit::NoWrap);
    setFrameShape(QFrame::NoFrame);
    setTabStopDistance(fontMetrics().horizontalAdvance(QLatin1Char(' ')) * 4);
    setCenterOnScroll(true);
    setVerticalScrollBarPolicy(Qt::ScrollBarAsNeeded);
    setHorizontalScrollBarPolicy(Qt::ScrollBarAsNeeded);
    QFont monospace;
#if defined(Q_OS_WIN)
    monospace.setFamily(QStringLiteral("Cascadia Mono"));
#elif defined(Q_OS_MACOS)
    monospace.setFamily(QStringLiteral("Menlo"));
#else
    monospace.setFamily(QStringLiteral("JetBrains Mono"));
#endif
    if (!QFontInfo(monospace).exactMatch())
        monospace = QFontDatabase::systemFont(QFontDatabase::FixedFont);
    monospace.setPointSizeF(10.5);
    setFont(monospace);

    m_lineNumberArea = new LineNumberWidget(this);
    m_highlighter = new CodeHighlighter(document());
    m_minimap = new Minimap(this);

    connect(this, &QPlainTextEdit::blockCountChanged, this,
            [this](int) { updateLineNumberAreaWidth(); });
    connect(this, &QPlainTextEdit::updateRequest, this, &CodeEditor::updateLineNumberArea);
    connect(this, &QPlainTextEdit::cursorPositionChanged, this, &CodeEditor::highlightCurrentLine);
    connect(this, &QPlainTextEdit::textChanged, this, [this]() {
        if (m_completer)
            buildCompleter();
    });
    updateLineNumberAreaWidth();
    highlightCurrentLine();

    m_findPanel = new QWidget(this);
    m_findPanel->setObjectName(QStringLiteral("FindPanel"));
    m_findPanel->setStyleSheet(QStringLiteral(
        "#FindPanel { background: palette(base); border: 1px solid palette(mid); border-radius: 6px; }"));
    auto* panelLayout = new QHBoxLayout(m_findPanel);
    panelLayout->setContentsMargins(6, 4, 6, 4);
    panelLayout->setSpacing(4);
    m_findEdit = new QLineEdit(m_findPanel);
    m_findEdit->setPlaceholderText(QStringLiteral("Find"));
    m_findEdit->setFixedWidth(180);
    m_replaceEdit = new QLineEdit(m_findPanel);
    m_replaceEdit->setPlaceholderText(QStringLiteral("Replace"));
    m_replaceEdit->setFixedWidth(160);
    m_findStatus = new QLabel(m_findPanel);
    m_findStatus->setProperty("role", QStringLiteral("muted"));
    auto* previous = new QToolButton(m_findPanel);
    previous->setText(QStringLiteral("↑"));
    auto* next = new QToolButton(m_findPanel);
    next->setText(QStringLiteral("↓"));
    auto* replace = new QToolButton(m_findPanel);
    replace->setText(QStringLiteral("Replace"));
    auto* replaceAll = new QToolButton(m_findPanel);
    replaceAll->setText(QStringLiteral("All"));
    auto* close = new QToolButton(m_findPanel);
    close->setText(QStringLiteral("×"));
    panelLayout->addWidget(m_findEdit);
    panelLayout->addWidget(previous);
    panelLayout->addWidget(next);
    panelLayout->addWidget(m_replaceEdit);
    panelLayout->addWidget(replace);
    panelLayout->addWidget(replaceAll);
    panelLayout->addWidget(m_findStatus);
    panelLayout->addWidget(close);
    m_findPanel->hide();
    connect(close, &QToolButton::clicked, m_findPanel, &QWidget::hide);
    connect(next, &QToolButton::clicked, this, [this]() { handleFind(false); });
    connect(previous, &QToolButton::clicked, this, [this]() { handleFind(true); });
    connect(m_findEdit, &QLineEdit::textChanged, this, [this](const QString& text) {
        if (text.isEmpty()) {
            m_findStatus->clear();
            return;
        }
        const QTextCursor start = textCursor();
        QTextCursor found = document()->find(text, start);
        if (found.isNull()) {
            found = document()->find(text, 0);
        }
        m_findStatus->setText(found.isNull() ? QStringLiteral("No matches") : QStringLiteral("Match found"));
    });
    connect(m_findEdit, &QLineEdit::returnPressed, this, [this]() { handleFind(false); });
    connect(replace, &QToolButton::clicked, this, [this]() {
        QTextCursor cursor = textCursor();
        if (cursor.hasSelection() && cursor.selectedText() == m_findEdit->text())
            cursor.insertText(m_replaceEdit->text());
        handleFind(false);
    });
    connect(replaceAll, &QToolButton::clicked, this, [this]() {
        const QString find = m_findEdit->text();
        if (find.isEmpty())
            return;
        const QString replacement = m_replaceEdit->text();
        QTextCursor cursor(document());
        cursor.beginEditBlock();
        QTextCursor found = document()->find(find, 0);
        int count = 0;
        while (!found.isNull()) {
            found.insertText(replacement);
            found = document()->find(find, found);
            ++count;
        }
        cursor.endEditBlock();
        m_findStatus->setText(QStringLiteral("Replaced %1").arg(count));
    });
    refreshFindPanelGeometry();
}

CodeEditor::~CodeEditor() = default;

void CodeEditor::setLanguage(const QString& language)
{
    m_language = language;
    m_highlighter->setLanguage(language);
    buildCompleter();
    setTabStopDistance(fontMetrics().horizontalAdvance(QLatin1Char(' ')) * 4);
}

void CodeEditor::setFilePath(const QString& path)
{
    m_filePath = path;
}

QString CodeEditor::filePath() const
{
    return m_filePath;
}

void CodeEditor::setDiagnostics(const QVector<ProjectDiagnostic>& diagnostics)
{
    m_diagnostics = diagnostics;
    applyDiagnostics();
    updateLineNumberAreaWidth();
}

void CodeEditor::clearDiagnostics()
{
    m_diagnostics.clear();
    setExtraSelections({});
    updateLineNumberAreaWidth();
}

void CodeEditor::applyDiagnostics()
{
    QList<QTextEdit::ExtraSelection> selections;
    {
        QTextEdit::ExtraSelection current;
        current.format.setBackground(palette().color(QPalette::Highlight).lighter(160));
        current.format.setProperty(QTextFormat::FullWidthSelection, true);
        current.cursor = textCursor();
        current.cursor.clearSelection();
        selections.append(current);
    }
    for (const ProjectDiagnostic& diagnostic : m_diagnostics) {
        if (diagnostic.line <= 0)
            continue;
        QTextCursor cursor(document()->findBlockByNumber(diagnostic.line - 1));
        if (cursor.isNull())
            continue;
        QTextEdit::ExtraSelection selection;
        selection.cursor = cursor;
        selection.format.setUnderlineStyle(QTextCharFormat::WaveUnderline);
        selection.format.setUnderlineColor(diagnostic.severity == QLatin1String("warning")
                                               ? QColor(QStringLiteral("#e3b341"))
                                               : QColor(QStringLiteral("#e06c75")));
        if (diagnostic.severity != QLatin1String("warning"))
            selection.format.setBackground(QColor(224, 108, 117, 20));
        selections.append(selection);
    }
    setExtraSelections(selections);
}

void CodeEditor::gotoLine(int line, int column)
{
    const QTextBlock block = document()->findBlockByNumber(qMax(0, line - 1));
    if (!block.isValid())
        return;
    QTextCursor cursor(block);
    if (column > 0)
        cursor.movePosition(QTextCursor::Right, QTextCursor::MoveAnchor, column - 1);
    setTextCursor(cursor);
    centerCursor();
    setFocus();
}

void CodeEditor::showFindPanel(bool withReplace)
{
    m_replaceEdit->setVisible(withReplace);
    m_findPanel->show();
    m_findPanel->raise();
    refreshFindPanelGeometry();
    if (textCursor().hasSelection())
        m_findEdit->setText(textCursor().selectedText());
    m_findEdit->setFocus();
    m_findEdit->selectAll();
}

bool CodeEditor::minimapVisible() const
{
    return m_minimap->isVisible();
}

void CodeEditor::setMinimapVisible(bool visible)
{
    m_minimap->setVisible(visible);
    setViewportMargins(lineNumberAreaWidth(), 0, visible ? m_minimap->width() : 0, 0);
}

void CodeEditor::setReadOnlyMode(bool readOnly)
{
    m_readOnlyMode = readOnly;
    setReadOnly(readOnly);
}

void CodeEditor::setModified(bool modified)
{
    document()->setModified(modified);
    Q_EMIT modificationChanged(modified);
}

bool CodeEditor::isModified() const
{
    return document()->isModified();
}

int CodeEditor::lineNumberAreaWidth() const
{
    int digits = 1;
    int max = qMax(1, blockCount());
    while (max >= 10) {
        max /= 10;
        ++digits;
    }
    return 12 + fontMetrics().horizontalAdvance(QLatin1Char('9')) * qMax(2, digits);
}

QWidget* CodeEditor::lineNumberArea() const
{
    return m_lineNumberArea;
}

void CodeEditor::updateLineNumberAreaWidth()
{
    setViewportMargins(lineNumberAreaWidth(), 0, m_minimap->isVisible() ? m_minimap->width() : 0, 0);
}

void CodeEditor::updateLineNumberArea(const QRect& rect, int dy)
{
    if (dy)
        m_lineNumberArea->scroll(0, dy);
    else
        m_lineNumberArea->update(0, rect.y(), m_lineNumberArea->width(), rect.height());
    if (rect.contains(viewport()->rect()))
        updateLineNumberAreaWidth();
    if (m_minimap->isVisible())
        m_minimap->update();
}

void CodeEditor::paintLineNumbers(QPaintEvent* event)
{
    QPainter painter(m_lineNumberArea);
    painter.fillRect(event->rect(), palette().color(QPalette::Base));
    QTextBlock block = firstVisibleBlock();
    int blockNumber = block.blockNumber();
    int top = static_cast<int>(blockBoundingGeometry(block).translated(contentOffset()).top());
    int bottom = top + static_cast<int>(blockBoundingRect(block).height());
    QHash<int, QString> severities;
    for (const ProjectDiagnostic& diagnostic : m_diagnostics)
        severities.insert(diagnostic.line, diagnostic.severity);
    while (block.isValid() && top <= event->rect().bottom()) {
        if (block.isVisible() && bottom >= event->rect().top()) {
            const int line = blockNumber + 1;
            if (severities.contains(line)) {
                const bool warning = severities.value(line) == QLatin1String("warning");
                painter.setBrush(warning ? QColor(QStringLiteral("#e3b341")) : QColor(QStringLiteral("#e06c75")));
                painter.setPen(Qt::NoPen);
                painter.drawEllipse(QPointF(6, top + fontMetrics().height() / 2.0), 2.5, 2.5);
            }
            painter.setPen(textCursor().blockNumber() == blockNumber
                               ? palette().color(QPalette::WindowText)
                               : palette().color(QPalette::PlaceholderText));
            painter.setFont(font());
            painter.drawText(0, top, m_lineNumberArea->width() - 8, fontMetrics().height(),
                             Qt::AlignRight, QString::number(line));
        }
        block = block.next();
        top = bottom;
        bottom = top + static_cast<int>(blockBoundingRect(block).height());
        ++blockNumber;
    }
    painter.fillRect(QRect(m_lineNumberArea->width() - 1, event->rect().y(), 1, event->rect().height()),
                     palette().color(QPalette::Mid));
}

void CodeEditor::highlightCurrentLine()
{
    applyDiagnostics();
}

void CodeEditor::resizeEvent(QResizeEvent* event)
{
    QPlainTextEdit::resizeEvent(event);
    const QRect cr = contentsRect();
    m_lineNumberArea->setGeometry(QRect(cr.left(), cr.top(), lineNumberAreaWidth(), cr.height()));
    if (m_minimap->isVisible())
        m_minimap->setGeometry(QRect(cr.right() - m_minimap->width() + 1, cr.top(),
                                     m_minimap->width(), cr.height()));
    refreshFindPanelGeometry();
}

void CodeEditor::refreshFindPanelGeometry()
{
    if (!m_findPanel || !m_findPanel->isVisible())
        return;
    m_findPanel->adjustSize();
    m_findPanel->move(width() - m_findPanel->width() - 22, 6);
}

void CodeEditor::keyPressEvent(QKeyEvent* event)
{
    if (m_completer && m_completer->popup()->isVisible()) {
        if (event->key() == Qt::Key_Enter || event->key() == Qt::Key_Return
            || event->key() == Qt::Key_Escape || event->key() == Qt::Key_Tab) {
            event->ignore();
            return;
        }
    }
    if (event->matches(QKeySequence::Find)) {
        showFindPanel(false);
        return;
    }
    if (event->key() == Qt::Key_S && event->modifiers() & Qt::ControlModifier) {
        emit saveRequested();
        return;
    }
    if ((event->key() == Qt::Key_Return || event->key() == Qt::Key_Enter)
        && (event->modifiers() & Qt::ControlModifier)) {
        emit runRequested();
        return;
    }
    if (event->key() == Qt::Key_Space && event->modifiers() & Qt::ControlModifier) {
        complete();
        return;
    }
    if (event->key() == Qt::Key_Tab && !(event->modifiers() & Qt::ShiftModifier)) {
        if (textCursor().hasSelection()) {
            // Indent selected blocks with four spaces.
            QTextCursor cursor = textCursor();
            const int start = cursor.selectionStart();
            const int end = cursor.selectionEnd();
            cursor.setPosition(start);
            cursor.beginEditBlock();
            while (cursor.position() <= end) {
                cursor.movePosition(QTextCursor::StartOfBlock);
                cursor.insertText(QStringLiteral("    "));
                if (!cursor.movePosition(QTextCursor::Down))
                    break;
            }
            cursor.endEditBlock();
        } else {
            insertPlainText(QStringLiteral("    "));
        }
        return;
    }
    if (event->key() == Qt::Key_Backtab) {
        QTextCursor cursor = textCursor();
        cursor.beginEditBlock();
        const int start = cursor.selectionStart();
        const int end = cursor.selectionEnd();
        cursor.setPosition(start);
        while (cursor.position() <= end) {
            cursor.movePosition(QTextCursor::StartOfBlock);
            if (cursor.block().text().startsWith(QStringLiteral("    "))) {
                cursor.movePosition(QTextCursor::Right, QTextCursor::KeepAnchor, 4);
                cursor.removeSelectedText();
            }
            if (!cursor.movePosition(QTextCursor::Down))
                break;
        }
        cursor.endEditBlock();
        return;
    }
    if (event->key() == Qt::Key_Return || event->key() == Qt::Key_Enter) {
        const QString line = textCursor().block().text();
        const int position = textCursor().positionInBlock();
        const QString before = line.left(position);
        QString indent = leadingWhitespace(line);
        const QString trimmed = before.trimmed();
        if (trimmed.endsWith(QLatin1Char(':')) || trimmed.endsWith(QLatin1Char('{')))
            indent += QStringLiteral("    ");
        QPlainTextEdit::keyPressEvent(event);
        insertPlainText(indent);
        return;
    }
    QPlainTextEdit::keyPressEvent(event);
    if (!event->text().isEmpty() && event->text().at(0).isLetter()
        && m_completer && !m_completer->popup()->isVisible()) {
        complete();
    }
}

QString CodeEditor::leadingWhitespace(const QString& line) const
{
    int index = 0;
    while (index < line.size() && (line.at(index) == QLatin1Char(' ') || line.at(index) == QLatin1Char('\t')))
        ++index;
    return line.left(index);
}

void CodeEditor::buildCompleter()
{
    if (!m_completer) {
        m_completer = new QCompleter(this);
        m_completer->setWidget(this);
        m_completer->setCompletionMode(QCompleter::PopupCompletion);
        m_completer->setCaseSensitivity(Qt::CaseInsensitive);
        m_completer->setFilterMode(Qt::MatchContains);
        connect(m_completer, QOverload<const QString&>::of(&QCompleter::activated), this,
                &CodeEditor::insertCompletion);
    }
    QStringList words = m_language == QLatin1String("python") ? pythonKeywords() : cppKeywords();
    words.append({QStringLiteral("sma"), QStringLiteral("ema"), QStringLiteral("rsi"),
                  QStringLiteral("macd"), QStringLiteral("zscore"), QStringLiteral("highest"),
                  QStringLiteral("lowest"), QStringLiteral("shift"), QStringLiteral("change"),
                  QStringLiteral("stdev"), QStringLiteral("strategy"), QStringLiteral("data"),
                  QStringLiteral("params"), QStringLiteral("close"), QStringLiteral("open"),
                  QStringLiteral("high"), QStringLiteral("low"), QStringLiteral("volume")});
    QRegularExpression wordPattern(QStringLiteral("[A-Za-z_][A-Za-z0-9_]{2,}"));
    auto iterator = wordPattern.globalMatch(toPlainText());
    int count = 0;
    while (iterator.hasNext() && count < 2000) {
        const QString word = iterator.next().captured();
        if (!words.contains(word))
            words.append(word);
        ++count;
    }
    words.removeDuplicates();
    m_completer->setModel(new QStringListModel(words, m_completer));
}

void CodeEditor::complete()
{
    if (!m_completer)
        buildCompleter();
    QString prefix;
    QTextCursor cursor = textCursor();
    cursor.select(QTextCursor::WordUnderCursor);
    prefix = cursor.selectedText();
    if (prefix.isEmpty())
        return;
    m_completer->setCompletionPrefix(prefix);
    if (m_completer->completionCount() == 0) {
        m_completer->popup()->hide();
        return;
    }
    QRect rect = cursorRect(cursor);
    rect.setWidth(m_completer->popup()->sizeHintForColumn(0)
                  + m_completer->popup()->verticalScrollBar()->sizeHint().width() + 20);
    m_completer->complete(rect);
}

void CodeEditor::insertCompletion(const QString& completion)
{
    if (!m_completer)
        return;
    QTextCursor cursor = textCursor();
    const int extra = completion.length() - m_completer->completionPrefix().length();
    cursor.movePosition(QTextCursor::Left);
    cursor.movePosition(QTextCursor::EndOfWord);
    cursor.insertText(completion.right(extra));
    setTextCursor(cursor);
}

void CodeEditor::handleFind(bool backwards)
{
    const QString text = m_findEdit->text();
    if (text.isEmpty())
        return;
    QTextDocument::FindFlags flags;
    if (backwards)
        flags |= QTextDocument::FindBackward;
    QTextCursor found = document()->find(text, textCursor(), flags);
    if (found.isNull())
        found = document()->find(text, backwards ? document()->characterCount() - 1 : 0, flags);
    if (found.isNull()) {
        m_findStatus->setText(QStringLiteral("No matches"));
        return;
    }
    setTextCursor(found);
    centerCursor();
    m_findStatus->setText(QStringLiteral("Match found"));
}

} // namespace quanta::desktop