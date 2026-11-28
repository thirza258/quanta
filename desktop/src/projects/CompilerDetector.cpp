#include "projects/CompilerDetector.h"

#include "system/Logger.h"

#include <QDir>
#include <QFileInfo>
#include <QFutureWatcher>
#include <QProcess>
#include <QStandardPaths>
#include <QtConcurrent>

namespace quanta::desktop {

namespace {

QString probe(const QString& path)
{
    if (path.isEmpty() || !QFileInfo::exists(path))
        return {};
    QProcess process;
    process.setProgram(path);
    process.setArguments({QStringLiteral("--version")});
    process.setProcessChannelMode(QProcess::MergedChannels);
    process.start();
    if (!process.waitForStarted(2000))
        return {};
    if (!process.waitForFinished(3000)) {
        process.kill();
        process.waitForFinished(500);
        return {};
    }
    QString output = QString::fromUtf8(process.readAllStandardOutput()).trimmed();
    if (output.isEmpty()) {
        QProcess fallback;
        fallback.setProgram(path);
        fallback.start();
        if (fallback.waitForStarted(2000) && fallback.waitForFinished(2000))
            output = QString::fromUtf8(fallback.readAllStandardOutput()).trimmed();
    }
    return output.section(QLatin1Char('\n'), 0, 0).trimmed();
}

QString findFirst(const QStringList& names)
{
    for (const QString& name : names) {
        const QString path = QStandardPaths::findExecutable(name);
        if (!path.isEmpty())
            return path;
    }
    return {};
}

} // namespace

CompilerDetector::CompilerDetector(QObject* parent)
    : QObject(parent)
{
}

QVector<CompilerInfo> CompilerDetector::candidates()
{
    QVector<CompilerInfo> result;
    auto add = [&result](const QString& id, const QString& display, const QString& language,
                         const QStringList& names) {
        CompilerInfo info;
        info.id = id;
        info.displayName = display;
        info.language = language;
        info.path = findFirst(names);
        info.available = !info.path.isEmpty();
        result.append(info);
    };
#if defined(Q_OS_WIN)
    add(QStringLiteral("msvc"), QStringLiteral("MSVC"), QStringLiteral("both"),
        {QStringLiteral("cl"), QStringLiteral("cl.exe")});
    add(QStringLiteral("clang-cl"), QStringLiteral("LLVM/Clang (clang-cl)"), QStringLiteral("both"),
        {QStringLiteral("clang-cl")});
    add(QStringLiteral("mingw-gcc"), QStringLiteral("MinGW GCC"), QStringLiteral("both"),
        {QStringLiteral("gcc"), QStringLiteral("gcc.exe")});
    add(QStringLiteral("mingw-g++"), QStringLiteral("MinGW G++"), QStringLiteral("cpp"),
        {QStringLiteral("g++"), QStringLiteral("g++.exe")});
    add(QStringLiteral("clang"), QStringLiteral("Clang"), QStringLiteral("both"),
        {QStringLiteral("clang"), QStringLiteral("clang.exe")});
    add(QStringLiteral("clang++"), QStringLiteral("Clang++"), QStringLiteral("cpp"),
        {QStringLiteral("clang++"), QStringLiteral("clang++.exe")});
#else
    add(QStringLiteral("gcc"), QStringLiteral("GCC"), QStringLiteral("both"),
        {QStringLiteral("gcc")});
    add(QStringLiteral("g++"), QStringLiteral("G++"), QStringLiteral("cpp"),
        {QStringLiteral("g++")});
    add(QStringLiteral("clang"), QStringLiteral("Clang"), QStringLiteral("both"),
        {QStringLiteral("clang")});
    add(QStringLiteral("clang++"), QStringLiteral("Clang++"), QStringLiteral("cpp"),
        {QStringLiteral("clang++")});
    add(QStringLiteral("cc"), QStringLiteral("System C compiler"), QStringLiteral("c"),
        {QStringLiteral("cc")});
    add(QStringLiteral("c++"), QStringLiteral("System C++ compiler"), QStringLiteral("cpp"),
        {QStringLiteral("c++")});
#endif
    QVector<CompilerInfo> unique;
    QStringList seen;
    for (const CompilerInfo& info : result) {
        if (info.path.isEmpty() || seen.contains(info.path))
            continue;
        seen.append(info.path);
        unique.append(info);
    }
    return unique;
}

QString CompilerDetector::findCompiler(const QString& language, const QString& overridePath)
{
    if (!overridePath.trimmed().isEmpty()) {
        const QFileInfo info(overridePath);
        if (info.exists() && info.isExecutable())
            return info.absoluteFilePath();
    }
    const bool cpp = language.compare(QLatin1String("cpp"), Qt::CaseInsensitive) == 0
        || language.compare(QLatin1String("c++"), Qt::CaseInsensitive) == 0;
    if (cpp) {
        const QString path = findFirst({QStringLiteral("g++"), QStringLiteral("clang++"),
                                        QStringLiteral("c++"), QStringLiteral("cl.exe")});
        if (!path.isEmpty())
            return path;
    }
    return findFirst({QStringLiteral("gcc"), QStringLiteral("clang"), QStringLiteral("cc"),
                      QStringLiteral("cl.exe")});
}

QStringList CompilerDetector::compileArguments(const QString& compilerPath, const QString& language,
                                               const QStringList& sources, const QString& output,
                                               bool sanitize)
{
    const bool msvc = QFileInfo(compilerPath).fileName().compare(QLatin1String("cl.exe"),
                                                                 Qt::CaseInsensitive) == 0;
    const bool cpp = language.compare(QLatin1String("cpp"), Qt::CaseInsensitive) == 0
        || language.compare(QLatin1String("c++"), Qt::CaseInsensitive) == 0;
    QStringList arguments;
    if (msvc) {
        arguments << (cpp ? QStringLiteral("/std:c++20") : QStringLiteral("/std:c17"))
                  << QStringLiteral("/O2") << QStringLiteral("/W4") << QStringLiteral("/EHsc")
                  << QStringLiteral("/nologo") << (QStringLiteral("/Fe:") + output);
        if (sanitize)
            arguments << QStringLiteral("/fsanitize=address");
        for (const QString& source : sources)
            arguments << QDir::toNativeSeparators(source);
    } else {
        arguments << (cpp ? QStringLiteral("-std=c++20") : QStringLiteral("-std=c17"))
                  << QStringLiteral("-O2") << QStringLiteral("-Wall") << QStringLiteral("-Wextra")
                  << QStringLiteral("-o") << output;
        if (sanitize) {
            arguments << QStringLiteral("-fsanitize=address,undefined")
                      << QStringLiteral("-fno-omit-frame-pointer") << QStringLiteral("-g");
        }
        for (const QString& source : sources)
            arguments << source;
        if (!cpp)
            arguments << QStringLiteral("-lm");
    }
    return arguments;
}

QStringList CompilerDetector::sanitizerArguments(const QString& compilerPath)
{
    const bool msvc = QFileInfo(compilerPath).fileName().compare(QLatin1String("cl.exe"),
                                                                 Qt::CaseInsensitive) == 0;
    return msvc ? QStringList{QStringLiteral("/fsanitize=address")}
                : QStringList{QStringLiteral("-fsanitize=address,undefined"),
                              QStringLiteral("-fno-omit-frame-pointer"), QStringLiteral("-g")};
}

void CompilerDetector::detect(std::function<void(const QVector<CompilerInfo>&)> callback)
{
    auto* watcher = new QFutureWatcher<QVector<CompilerInfo>>(this);
    connect(watcher, &QFutureWatcher<QVector<CompilerInfo>>::finished, this, [this, watcher, callback]() {
        QVector<CompilerInfo> result = watcher->result();
        watcher->deleteLater();
        emit detected(result);
        if (callback)
            callback(result);
    });
    watcher->setFuture(QtConcurrent::run([]() {
        QVector<CompilerInfo> result = candidates();
        for (CompilerInfo& info : result) {
            if (!info.available)
                continue;
            info.version = probe(info.path);
        }
        return result;
    }));
}

QString CompilerDetector::probeVersion(const QString& path)
{
    return probe(path);
}

} // namespace quanta::desktop