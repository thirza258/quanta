#pragma once

#include <QObject>
#include <QString>
#include <QStringList>
#include <QVector>
#include <functional>

namespace quanta::desktop {

struct CompilerInfo
{
    QString id;
    QString displayName;
    QString path;
    QString language; // "c", "cpp", or "both"
    QString version;
    bool available = false;
};

class CompilerDetector : public QObject
{
    Q_OBJECT
public:
    explicit CompilerDetector(QObject* parent = nullptr);

    static QVector<CompilerInfo> candidates();
    static QString findCompiler(const QString& language, const QString& overridePath = {});
    static QStringList compileArguments(const QString& compilerPath, const QString& language,
                                        const QStringList& sources, const QString& output,
                                        bool sanitize = false);
    static QStringList sanitizerArguments(const QString& compilerPath);

    void detect(std::function<void(const QVector<CompilerInfo>&)> callback);

signals:
    void detected(const QVector<CompilerInfo>& compilers);

private:
    static QString probeVersion(const QString& path);
};

} // namespace quanta::desktop