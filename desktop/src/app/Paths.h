#pragma once

#include <QString>

namespace quanta::desktop::Paths {

QString appDataDir();
QString cacheDir();
QString logsDir();
QString defaultWorkspace();
QString configFile();

QString projectsDir(const QString& workspace);
QString datasetsDir(const QString& workspace);
QString experimentsDir(const QString& workspace);
QString exportsDir(const QString& workspace);
QString reportsDir(const QString& workspace);
QString notebooksDir(const QString& workspace);
QString cacheSubdir(const QString& workspace);
QString recoveryDir(const QString& workspace);
QString executionsDir(const QString& workspace);

bool ensureDir(const QString& path, QString* error = nullptr);
bool isWritable(const QString& path);
QString displayPath(const QString& path);

} // namespace quanta::desktop::Paths