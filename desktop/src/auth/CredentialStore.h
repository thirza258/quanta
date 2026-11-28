#pragma once

#include <QByteArray>
#include <QString>
#include <optional>

namespace quanta::desktop::CredentialStore {

bool initialize();
bool isAvailable();
QString backendName();

bool persist(const QString& key, const QByteArray& secret, QString* error = nullptr);
std::optional<QByteArray> load(const QString& key, QString* error = nullptr);
bool remove(const QString& key, QString* error = nullptr);

} // namespace quanta::desktop::CredentialStore