#pragma once

#include <QHash>
#include <QJsonArray>
#include <QJsonObject>
#include <QWidget>

#include "ai/AiService.h"
#include "ai/NewsNarrative.h"
#include "app/AppContext.h"

class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QTextBrowser;

namespace quanta::desktop {

/// The run's newsroom: every released headline, a reading pane, and an
/// inspector that says where the text in front of you came from.
///
/// The simulation decides what happens. This page only reports it. An article
/// is the engine's own summary until the reader asks for an expansion, and a
/// generated expansion is labelled as generated for as long as it is on screen.
class NewsroomPage : public QWidget
{
    Q_OBJECT
public:
    explicit NewsroomPage(const AppContext& context, QWidget* parent = nullptr);

    void refresh();

private:
    QWidget* buildFilters();
    QWidget* buildReader();
    QWidget* buildInspector();

    void reload();
    void rebuildList();
    void rebuildFilterOptions();
    void showSelected();
    void expandSelected();
    void renderArticle(const ai::NewsEvent& event, const ai::Narrative& narrative);
    void renderInspector(const ai::NewsEvent& event, const ai::Narrative& narrative);
    void renderRelated(const ai::NewsEvent& event);
    void updateExpandButton();

    QJsonArray feedItems() const;
    ai::Narrative narrativeFor(const ai::NewsEvent& event) const;
    ai::UniverseFacts universeFacts() const;
    bool matchesFilters(const ai::NewsEvent& event) const;
    bool findEvent(const QString& id, ai::NewsEvent* out) const;

    AppContext m_context;
    QComboBox* m_symbol = nullptr;
    QComboBox* m_sector = nullptr;
    QComboBox* m_sentiment = nullptr;
    QComboBox* m_impact = nullptr;
    QComboBox* m_source = nullptr;
    QLineEdit* m_search = nullptr;
    QListWidget* m_list = nullptr;
    QLabel* m_count = nullptr;
    QLabel* m_notice = nullptr;
    QLabel* m_headline = nullptr;
    QLabel* m_meta = nullptr;
    QLabel* m_origin = nullptr;
    QTextBrowser* m_article = nullptr;
    QPushButton* m_expand = nullptr;
    QLabel* m_inspector = nullptr;
    QListWidget* m_related = nullptr;
    QString m_selectedId;
    QJsonObject m_feed;         ///< This page's own read. The desk keeps its own.
    /// Expansions already paid for, by event id, so a clock tick does not throw
    /// away an article or ask for it twice.
    QHash<QString, ai::Narrative> m_narratives;
    int m_requestToken = 0;
    bool m_rebuilding = false;
    bool m_loading = false;
    bool m_expanding = false;
    bool m_pending = false;
};

} // namespace quanta::desktop
