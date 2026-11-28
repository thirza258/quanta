#include "auth/CredentialStore.h"

#include "system/Logger.h"

#include <QHash>
#include <QMutex>
#include <QMutexLocker>
#include <QtGlobal>

#include <string>

#if defined(Q_OS_LINUX)
#include <QDBusArgument>
#include <QDBusConnection>
#include <QDBusConnectionInterface>
#include <QDBusInterface>
#include <QDBusMessage>
#include <QDBusObjectPath>
#include <QDBusVariant>
#elif defined(Q_OS_WIN)
#include <windows.h>
#include <wincred.h>
#elif defined(Q_OS_MACOS)
#include <Security/Security.h>
#endif

namespace quanta::desktop::CredentialStore {

namespace {

constexpr auto kService = "org.freedesktop.secrets";
constexpr auto kServicePath = "/org/freedesktop/secrets";
constexpr auto kServiceInterface = "org.freedesktop.Secret.Service";
constexpr auto kCollectionInterface = "org.freedesktop.Secret.Collection";
constexpr auto kItemInterface = "org.freedesktop.Secret.Item";
constexpr auto kSessionInterface = "org.freedesktop.Secret.Session";
constexpr auto kPromptInterface = "org.freedesktop.Secret.Prompt";
constexpr auto kApplicationAttribute = "quanta-desktop";

QMutex g_mutex;
bool g_initialized = false;
bool g_available = false;
QString g_backend = QStringLiteral("unavailable");
QHash<QString, QByteArray> g_memory;

QString memoryBackend()
{
#if defined(Q_OS_WIN)
    return QStringLiteral("Windows Credential Manager");
#elif defined(Q_OS_MACOS)
    return QStringLiteral("macOS Keychain");
#elif defined(Q_OS_LINUX)
    return QStringLiteral("Secret Service");
#else
    return QStringLiteral("session memory");
#endif
}

#if defined(Q_OS_LINUX)

class SecretService
{
public:
    bool available()
    {
        if (m_checked)
            return m_ok;
        m_checked = true;
        const QDBusConnection bus = QDBusConnection::sessionBus();
        if (!bus.isConnected())
            return m_ok = false;
        if (!bus.interface() || !bus.interface()->isServiceRegistered(QString::fromLatin1(kService)))
            return m_ok = false;
        return m_ok = openSession();
    }

    std::optional<QByteArray> load(const QString& key)
    {
        QString error;
        const QString item = findItem(key, &error);
        if (item.isEmpty())
            return std::nullopt;
        QDBusInterface iface(QString::fromLatin1(kService), item, QString::fromLatin1(kItemInterface),
                             QDBusConnection::sessionBus());
        const QDBusMessage reply = iface.call(QStringLiteral("GetSecret"), m_session);
        if (reply.type() != QDBusMessage::ReplyMessage) {
            Logger::warning(QStringLiteral("credentials"), QStringLiteral("Secret Service GetSecret failed."),
                            {{QStringLiteral("error"), reply.errorMessage()}});
            return std::nullopt;
        }
        const QVariant value = reply.arguments().value(0);
        const QDBusArgument argument = value.value<QDBusArgument>();
        QDBusObjectPath session;
        QByteArray parameters;
        QByteArray secret;
        QString contentType;
        argument.beginStructure();
        argument >> session >> parameters >> secret >> contentType;
        argument.endStructure();
        return secret;
    }

    bool persist(const QString& key, const QByteArray& secret, QString* error)
    {
        QVariantMap attributes;
        attributes.insert(QStringLiteral("application"), QString::fromLatin1(kApplicationAttribute));
        attributes.insert(QStringLiteral("key"), key);

        QVariantMap properties;
        properties.insert(QStringLiteral("org.freedesktop.Secret.Item.Label"),
                          QStringLiteral("Quanta Desktop — %1").arg(key));
        properties.insert(QStringLiteral("org.freedesktop.Secret.Item.Attributes"), attributes);

        QDBusArgument secretArgument;
        secretArgument.beginStructure();
        secretArgument << QDBusObjectPath(m_session) << QByteArray() << secret
                       << QStringLiteral("text/plain");
        secretArgument.endStructure();

        QDBusInterface iface(QString::fromLatin1(kService), m_collection,
                             QString::fromLatin1(kCollectionInterface), QDBusConnection::sessionBus());
        const QDBusMessage reply =
            iface.call(QStringLiteral("CreateItem"), properties, QVariant::fromValue(secretArgument), true);
        if (reply.type() != QDBusMessage::ReplyMessage) {
            if (error)
                *error = QStringLiteral("The system keyring refused the request: %1").arg(reply.errorMessage());
            return false;
        }
        const QDBusObjectPath itemPath = reply.arguments().value(0).value<QDBusObjectPath>();
        const QDBusObjectPath promptPath = reply.arguments().value(1).value<QDBusObjectPath>();
        Q_UNUSED(itemPath)
        if (promptPath.path() != QLatin1String("/")) {
            if (error)
                *error = QStringLiteral("Unlock the system keyring and try again.");
            return false;
        }
        return true;
    }

    bool remove(const QString& key, QString* error)
    {
        const QString item = findItem(key, error);
        if (item.isEmpty())
            return true;
        QDBusInterface iface(QString::fromLatin1(kService), item, QString::fromLatin1(kItemInterface),
                             QDBusConnection::sessionBus());
        const QDBusMessage reply = iface.call(QStringLiteral("Delete"));
        if (reply.type() != QDBusMessage::ReplyMessage) {
            if (error)
                *error = QStringLiteral("The system keyring refused the request: %1").arg(reply.errorMessage());
            return false;
        }
        const QDBusObjectPath promptPath = reply.arguments().value(0).value<QDBusObjectPath>();
        if (promptPath.path() != QLatin1String("/")) {
            if (error)
                *error = QStringLiteral("Unlock the system keyring and try again.");
            return false;
        }
        return true;
    }

private:
    bool openSession()
    {
        QDBusInterface service(QString::fromLatin1(kService), QString::fromLatin1(kServicePath),
                               QString::fromLatin1(kServiceInterface), QDBusConnection::sessionBus());
        const QDBusMessage reply =
            service.call(QStringLiteral("OpenSession"), QStringLiteral("plain"),
                         QVariant::fromValue(QDBusVariant(QString())));
        if (reply.type() != QDBusMessage::ReplyMessage)
            return false;
        const QDBusObjectPath sessionPath = reply.arguments().value(0).value<QDBusObjectPath>();
        if (sessionPath.path() == QLatin1String("/"))
            return false;
        m_session = sessionPath.path();

        const QDBusMessage alias = service.call(QStringLiteral("ReadAlias"), QStringLiteral("default"));
        QString collection;
        if (alias.type() == QDBusMessage::ReplyMessage)
            collection = alias.arguments().value(0).value<QDBusObjectPath>().path();
        if (collection.isEmpty() || collection == QLatin1String("/")) {
            QVariantMap properties;
            properties.insert(QStringLiteral("org.freedesktop.Secret.Collection.Label"),
                              QStringLiteral("Quanta Desktop"));
            const QDBusMessage created =
                service.call(QStringLiteral("CreateCollection"), properties, QStringLiteral("default"));
            if (created.type() != QDBusMessage::ReplyMessage)
                return false;
            collection = created.arguments().value(0).value<QDBusObjectPath>().path();
            const QDBusObjectPath promptPath = created.arguments().value(1).value<QDBusObjectPath>();
            if (collection.isEmpty() || collection == QLatin1String("/")) {
                Q_UNUSED(promptPath)
                return false;
                const QDBusMessage retried = service.call(QStringLiteral("ReadAlias"), QStringLiteral("default"));
                if (retried.type() == QDBusMessage::ReplyMessage)
                    collection = retried.arguments().value(0).value<QDBusObjectPath>().path();
                if (collection.isEmpty() || collection == QLatin1String("/"))
                    return false;
            }
        }
        m_collection = collection;
        return true;
    }

    QString findItem(const QString& key, QString* error)
    {
        QVariantMap attributes;
        attributes.insert(QStringLiteral("application"), QString::fromLatin1(kApplicationAttribute));
        attributes.insert(QStringLiteral("key"), key);
        QDBusInterface service(QString::fromLatin1(kService), QString::fromLatin1(kServicePath),
                               QString::fromLatin1(kServiceInterface), QDBusConnection::sessionBus());
        const QDBusMessage reply = service.call(QStringLiteral("SearchItems"), attributes);
        if (reply.type() != QDBusMessage::ReplyMessage) {
            if (error)
                *error = QStringLiteral("The system keyring is unavailable: %1").arg(reply.errorMessage());
            return {};
        }
        const QDBusArgument unlockedArgument = reply.arguments().value(0).value<QDBusArgument>();
        QStringList paths;
        unlockedArgument.beginArray();
        while (!unlockedArgument.atEnd()) {
            QDBusObjectPath path;
            unlockedArgument >> path;
            paths.append(path.path());
        }
        unlockedArgument.endArray();
        if (!paths.isEmpty())
            return paths.first();

        const QDBusArgument lockedArgument = reply.arguments().value(1).value<QDBusArgument>();
        QStringList lockedPaths;
        lockedArgument.beginArray();
        while (!lockedArgument.atEnd()) {
            QDBusObjectPath path;
            lockedArgument >> path;
            lockedPaths.append(path.path());
        }
        lockedArgument.endArray();
        if (lockedPaths.isEmpty())
            return {};
        const QDBusMessage unlocked = service.call(QStringLiteral("Unlock"), lockedPaths);
        if (unlocked.type() != QDBusMessage::ReplyMessage) {
            if (error)
                *error = QStringLiteral("Unlock your system keyring and try again.");
            return {};
        }
        const QDBusObjectPath promptPath = unlocked.arguments().value(1).value<QDBusObjectPath>();
        if (promptPath.path() != QLatin1String("/")) {
            if (error)
                *error = QStringLiteral("Unlock the system keyring and try again.");
            return {};
        }
        const QDBusArgument resultArgument = unlocked.arguments().value(0).value<QDBusArgument>();
        resultArgument.beginArray();
        QString result;
        while (!resultArgument.atEnd()) {
            QDBusObjectPath path;
            resultArgument >> path;
            if (result.isEmpty())
                result = path.path();
        }
        resultArgument.endArray();
        return result;
    }

    bool m_checked = false;
    bool m_ok = false;
    QString m_session;
    QString m_collection;
};

SecretService g_secretService;

bool linuxLoad(const QString& key, QByteArray* out, QString* error)
{
    if (!g_secretService.available())
        return false;
    const auto value = g_secretService.load(key);
    if (!value) {
        if (error)
            *error = QStringLiteral("No saved credential was found.");
        return false;
    }
    *out = *value;
    return true;
}

#elif defined(Q_OS_WIN)

bool winCredWrite(const QString& key, const QByteArray& secret, QString* error)
{
    const std::wstring target = QStringLiteral("Quanta/%1").arg(key).toStdWString();
    CREDENTIALW credential{};
    credential.Type = CRED_TYPE_GENERIC;
    credential.TargetName = const_cast<LPWSTR>(target.c_str());
    credential.Comment = const_cast<LPWSTR>(L"Quanta Desktop secure credential");
    credential.CredentialBlobSize = static_cast<DWORD>(secret.size());
    credential.CredentialBlob = reinterpret_cast<LPBYTE>(const_cast<char*>(secret.constData()));
    credential.Persist = CRED_PERSIST_LOCAL_MACHINE;
    credential.UserName = const_cast<LPWSTR>(L"Quanta");
    if (!CredWriteW(&credential, 0)) {
        if (error)
            *error = QStringLiteral("Windows Credential Manager rejected the credential (error %1).")
                         .arg(GetLastError());
        return false;
    }
    return true;
}

bool winCredRead(const QString& key, QByteArray* out, QString* error)
{
    const std::wstring target = QStringLiteral("Quanta/%1").arg(key).toStdWString();
    PCREDENTIALW credential = nullptr;
    if (!CredReadW(target.c_str(), CRED_TYPE_GENERIC, 0, &credential)) {
        const DWORD code = GetLastError();
        if (error) {
            *error = code == ERROR_NOT_FOUND ? QStringLiteral("No saved credential was found.")
                                             : QStringLiteral("Windows Credential Manager could not read the credential (error %1).").arg(code);
        }
        return false;
    }
    *out = QByteArray(reinterpret_cast<const char*>(credential->CredentialBlob),
                      static_cast<int>(credential->CredentialBlobSize));
    CredFree(credential);
    return true;
}

bool winCredDelete(const QString& key, QString* error)
{
    const std::wstring target = QStringLiteral("Quanta/%1").arg(key).toStdWString();
    if (!CredDeleteW(target.c_str(), CRED_TYPE_GENERIC, 0)) {
        const DWORD code = GetLastError();
        if (code == ERROR_NOT_FOUND)
            return true;
        if (error)
            *error = QStringLiteral("Windows Credential Manager could not delete the credential (error %1).").arg(code);
        return false;
    }
    return true;
}

#elif defined(Q_OS_MACOS)

QString keychainService()
{
    return QStringLiteral("id.nevatal.quanta");
}

bool macLoad(const QString& key, QByteArray* out, QString* error)
{
    const QByteArray service = keychainService().toUtf8();
    const QByteArray account = key.toUtf8();
    CFMutableDictionaryRef query = CFDictionaryCreateMutable(nullptr, 0, &kCFTypeDictionaryKeyCallBacks,
                                                             &kCFTypeDictionaryValueCallBacks);
    CFDictionarySetValue(query, kSecClass, kSecClassGenericPassword);
    CFStringRef serviceRef = CFStringCreateWithBytes(nullptr, reinterpret_cast<const UInt8*>(service.constData()),
                                                     service.size(), kCFStringEncodingUTF8, false);
    CFStringRef accountRef = CFStringCreateWithBytes(nullptr, reinterpret_cast<const UInt8*>(account.constData()),
                                                     account.size(), kCFStringEncodingUTF8, false);
    CFDictionarySetValue(query, kSecAttrService, serviceRef);
    CFDictionarySetValue(query, kSecAttrAccount, accountRef);
    CFDictionarySetValue(query, kSecReturnData, kCFBooleanTrue);
    CFDictionarySetValue(query, kSecMatchLimit, kSecMatchLimitOne);
    CFTypeRef result = nullptr;
    const OSStatus status = SecItemCopyMatching(query, &result);
    CFRelease(serviceRef);
    CFRelease(accountRef);
    CFRelease(query);
    if (status == errSecItemNotFound) {
        if (error)
            *error = QStringLiteral("No saved credential was found.");
        return false;
    }
    if (status != errSecSuccess) {
        if (error)
            *error = QStringLiteral("macOS Keychain could not read the credential (status %1).").arg(status);
        return false;
    }
    const CFDataRef data = static_cast<CFDataRef>(result);
    *out = QByteArray(reinterpret_cast<const char*>(CFDataGetBytePtr(data)), static_cast<int>(CFDataGetLength(data)));
    CFRelease(result);
    return true;
}

bool macPersist(const QString& key, const QByteArray& secret, QString* error)
{
    const QByteArray service = keychainService().toUtf8();
    const QByteArray account = key.toUtf8();
    CFStringRef serviceRef = CFStringCreateWithBytes(nullptr, reinterpret_cast<const UInt8*>(service.constData()),
                                                     service.size(), kCFStringEncodingUTF8, false);
    CFStringRef accountRef = CFStringCreateWithBytes(nullptr, reinterpret_cast<const UInt8*>(account.constData()),
                                                     account.size(), kCFStringEncodingUTF8, false);
    CFDataRef dataRef = CFDataCreate(nullptr, reinterpret_cast<const UInt8*>(secret.constData()), secret.size());
    CFMutableDictionaryRef query = CFDictionaryCreateMutable(nullptr, 0, &kCFTypeDictionaryKeyCallBacks,
                                                             &kCFTypeDictionaryValueCallBacks);
    CFDictionarySetValue(query, kSecClass, kSecClassGenericPassword);
    CFDictionarySetValue(query, kSecAttrService, serviceRef);
    CFDictionarySetValue(query, kSecAttrAccount, accountRef);
    CFMutableDictionaryRef update = CFDictionaryCreateMutable(nullptr, 0, &kCFTypeDictionaryKeyCallBacks,
                                                              &kCFTypeDictionaryValueCallBacks);
    CFDictionarySetValue(update, kSecValueData, dataRef);
    OSStatus status = SecItemUpdate(query, update);
    if (status == errSecItemNotFound) {
        CFDictionarySetValue(query, kSecValueData, dataRef);
        CFDictionarySetValue(query, kSecAttrAccessible, kSecAttrAccessibleAfterFirstUnlock);
        status = SecItemAdd(query, nullptr);
    }
    CFRelease(serviceRef);
    CFRelease(accountRef);
    CFRelease(dataRef);
    CFRelease(query);
    CFRelease(update);
    if (status != errSecSuccess) {
        if (error)
            *error = QStringLiteral("macOS Keychain rejected the credential (status %1).").arg(status);
        return false;
    }
    return true;
}

bool macRemove(const QString& key, QString* error)
{
    const QByteArray service = keychainService().toUtf8();
    const QByteArray account = key.toUtf8();
    CFStringRef serviceRef = CFStringCreateWithBytes(nullptr, reinterpret_cast<const UInt8*>(service.constData()),
                                                     service.size(), kCFStringEncodingUTF8, false);
    CFStringRef accountRef = CFStringCreateWithBytes(nullptr, reinterpret_cast<const UInt8*>(account.constData()),
                                                     account.size(), kCFStringEncodingUTF8, false);
    CFMutableDictionaryRef query = CFDictionaryCreateMutable(nullptr, 0, &kCFTypeDictionaryKeyCallBacks,
                                                             &kCFTypeDictionaryValueCallBacks);
    CFDictionarySetValue(query, kSecClass, kSecClassGenericPassword);
    CFDictionarySetValue(query, kSecAttrService, serviceRef);
    CFDictionarySetValue(query, kSecAttrAccount, accountRef);
    const OSStatus status = SecItemDelete(query);
    CFRelease(serviceRef);
    CFRelease(accountRef);
    CFRelease(query);
    if (status != errSecSuccess && status != errSecItemNotFound) {
        if (error)
            *error = QStringLiteral("macOS Keychain could not delete the credential (status %1).").arg(status);
        return false;
    }
    return true;
}

#endif

} // namespace

bool initialize()
{
    QMutexLocker locker(&g_mutex);
    if (g_initialized)
        return g_available;
    g_initialized = true;
#if defined(Q_OS_LINUX)
    g_available = g_secretService.available();
    g_backend = g_available ? QStringLiteral("Secret Service (D-Bus)") : memoryBackend();
#elif defined(Q_OS_WIN) || defined(Q_OS_MACOS)
    g_available = true;
    g_backend = memoryBackend();
#else
    g_available = false;
    g_backend = memoryBackend();
#endif
    if (!g_available) {
        Logger::warning(QStringLiteral("credentials"),
                        QStringLiteral("No OS keyring is available. Session credentials will live only in memory."));
    }
    return g_available;
}

bool isAvailable()
{
    QMutexLocker locker(&g_mutex);
    return g_available;
}

QString backendName()
{
    QMutexLocker locker(&g_mutex);
    return g_backend;
}

bool persist(const QString& key, const QByteArray& secret, QString* error)
{
    QMutexLocker locker(&g_mutex);
    if (!g_available) {
        g_memory.insert(key, secret);
        if (error)
            *error = QStringLiteral("Credentials are stored for this session only because no OS keyring is available.");
        return false;
    }
#if defined(Q_OS_LINUX)
    return g_secretService.persist(key, secret, error);
#elif defined(Q_OS_WIN)
    return winCredWrite(key, secret, error);
#elif defined(Q_OS_MACOS)
    return macPersist(key, secret, error);
#else
    g_memory.insert(key, secret);
    return false;
#endif
}

std::optional<QByteArray> load(const QString& key, QString* error)
{
    QMutexLocker locker(&g_mutex);
    if (!g_available) {
        if (g_memory.contains(key))
            return g_memory.value(key);
        if (error)
            *error = QStringLiteral("No saved credential was found.");
        return std::nullopt;
    }
#if defined(Q_OS_LINUX)
    QByteArray value;
    if (linuxLoad(key, &value, error))
        return value;
    return std::nullopt;
#elif defined(Q_OS_WIN)
    QByteArray value;
    if (winCredRead(key, &value, error))
        return value;
    return std::nullopt;
#elif defined(Q_OS_MACOS)
    QByteArray value;
    if (macLoad(key, &value, error))
        return value;
    return std::nullopt;
#else
    return std::nullopt;
#endif
}

bool remove(const QString& key, QString* error)
{
    QMutexLocker locker(&g_mutex);
    if (!g_available) {
        g_memory.remove(key);
        return true;
    }
#if defined(Q_OS_LINUX)
    return g_secretService.remove(key, error);
#elif defined(Q_OS_WIN)
    return winCredDelete(key, error);
#elif defined(Q_OS_MACOS)
    return macRemove(key, error);
#else
    return true;
#endif
}

} // namespace quanta::desktop::CredentialStore