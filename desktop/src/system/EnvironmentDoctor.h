#pragma once

#include <QObject>
#include <QString>
#include <QVector>
#include <functional>

namespace quanta::desktop {

class ApiClient;
class Settings;
class WorkspaceManager;

struct DoctorCheck
{
    enum class Status { Ok, Warning, Fail };
    QString name;
    Status status = Status::Warning;
    QString detail;
    QString action;
};

class EnvironmentDoctor : public QObject
{
    Q_OBJECT
public:
    EnvironmentDoctor(Settings& settings, WorkspaceManager& workspace, ApiClient& api,
                      QObject* parent = nullptr);

    using Callback = std::function<void(const QVector<DoctorCheck>&)>;
    void run(Callback callback);

signals:
    void completed(const QVector<DoctorCheck>& checks);

private:
    Settings& m_settings;
    WorkspaceManager& m_workspace;
    ApiClient& m_api;
};

} // namespace quanta::desktop