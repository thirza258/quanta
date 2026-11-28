#pragma once

#include <QPlainTextEdit>
#include <QVector>

class QCompleter;
class QLabel;
class QLineEdit;

namespace quanta::desktop {

struct ProjectDiagnostic;
class CodeHighlighter;
class Minimap;

class CodeEditor : public QPlainTextEdit
{
    Q_OBJECT
public:
    explicit CodeEditor(QWidget* parent = nullptr);
    ~CodeEditor() override;

    void setLanguage(const QString& language);
    void setFilePath(const QString& path);
    QString filePath() const;

    void setDiagnostics(const QVector<ProjectDiagnostic>& diagnostics);
    void clearDiagnostics();
    void gotoLine(int line, int column = 0);
    void showFindPanel(bool withReplace = false);
    bool minimapVisible() const;
    void setMinimapVisible(bool visible);
    void setReadOnlyMode(bool readOnly);
    void setModified(bool modified);
    bool isModified() const;

signals:
    void runRequested();
    void saveRequested();

public:
    int lineNumberAreaWidth() const;
    void paintLineNumbers(QPaintEvent* event);
    QWidget* lineNumberArea() const;

protected:
    void resizeEvent(QResizeEvent* event) override;
    void keyPressEvent(QKeyEvent* event) override;

private:
    void updateLineNumberAreaWidth();
    void updateLineNumberArea(const QRect& rect, int dy);
    void highlightCurrentLine();
    void applyDiagnostics();
    void buildCompleter();
    void complete();
    void insertCompletion(const QString& completion);
    void handleFind(bool backwards);
    void refreshFindPanelGeometry();
    QString leadingWhitespace(const QString& line) const;

    QWidget* m_lineNumberArea = nullptr;
    CodeHighlighter* m_highlighter = nullptr;
    Minimap* m_minimap = nullptr;
    QWidget* m_findPanel = nullptr;
    QLineEdit* m_findEdit = nullptr;
    QLineEdit* m_replaceEdit = nullptr;
    QLabel* m_findStatus = nullptr;
    QCompleter* m_completer = nullptr;
    QVector<ProjectDiagnostic> m_diagnostics;
    QString m_filePath;
    QString m_language = QStringLiteral("python");
    bool m_readOnlyMode = false;
};

} // namespace quanta::desktop