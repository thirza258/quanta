#pragma once

#include <QWidget>

#include "app/AppContext.h"

class QCheckBox;
class QComboBox;
class QDoubleSpinBox;
class QLabel;
class QLineEdit;
class QPlainTextEdit;
class QPushButton;
class QSpinBox;

namespace quanta::desktop {

/// Provider, usage, budget, privacy and diagnostics for the AI layer.
///
/// Everything here is off until the user turns it on, and the page says in
/// plain words what each setting sends and to whom.
class AiControlCenterPage : public QWidget
{
    Q_OBJECT
public:
    explicit AiControlCenterPage(const AppContext& context, QWidget* parent = nullptr);

    void refresh();

private:
    QWidget* buildProviderSection();
    QWidget* buildBudgetSection();
    QWidget* buildPrivacySection();
    QWidget* buildDiagnosticsSection();

    void applyProvider();
    void applyBudget();
    void saveKey();
    void clearKey();
    void detectModels();
    void runDiagnostics();
    void clearCache();
    void appendDiagnostic(const QString& line);
    void updateProviderFields();

    AppContext m_context;
    QCheckBox* m_enabled = nullptr;
    QComboBox* m_provider = nullptr;
    QLineEdit* m_baseUrl = nullptr;
    QComboBox* m_model = nullptr;
    QLineEdit* m_apiKey = nullptr;
    QLabel* m_keyState = nullptr;
    QDoubleSpinBox* m_temperature = nullptr;
    QSpinBox* m_maxTokens = nullptr;
    QDoubleSpinBox* m_inputCost = nullptr;
    QDoubleSpinBox* m_outputCost = nullptr;
    QDoubleSpinBox* m_maxCost = nullptr;
    QSpinBox* m_maxRequests = nullptr;
    QSpinBox* m_maxEvents = nullptr;
    QComboBox* m_sharing = nullptr;
    QLabel* m_usage = nullptr;
    QLabel* m_privacyNote = nullptr;
    QPlainTextEdit* m_diagnostics = nullptr;
    QPushButton* m_detect = nullptr;
};

} // namespace quanta::desktop
