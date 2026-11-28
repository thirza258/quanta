#include "workspace/Archive.h"

#include "system/Logger.h"

#include <cstring>

#include <QDir>
#include <QDirIterator>
#include <QFile>
#include <QFileInfo>
#include <QSaveFile>
#include <QStandardPaths>

extern "C" {
#include "miniz.h"
}

namespace quanta::desktop {

namespace {

constexpr qint64 kMaxEntryBytes = 512LL * 1024 * 1024;
constexpr int kMaxEntries = 50000;

QString zipError(mz_zip_archive* archive)
{
    const mz_zip_error error = mz_zip_get_last_error(archive);
    const char* message = mz_zip_get_error_string(error);
    return message ? QString::fromUtf8(message) : QStringLiteral("Archive operation failed.");
}

bool writeFileAtomically(const QString& path, const QByteArray& data)
{
    QSaveFile file(path);
    if (!file.open(QIODevice::WriteOnly))
        return false;
    if (file.write(data) != data.size())
        return false;
    return file.commit();
}

} // namespace

bool Archive::isSafeEntryPath(const QString& entry, QString* reason)
{
    auto reject = [reason](const QString& message) {
        if (reason)
            *reason = message;
        return false;
    };
    if (entry.isEmpty())
        return reject(QStringLiteral("The archive contains an empty path."));
    if (entry.contains(QChar(0)))
        return reject(QStringLiteral("The archive contains an invalid path."));
    if (entry.startsWith(QLatin1Char('/')) || entry.startsWith(QLatin1Char('\\')))
        return reject(QStringLiteral("The archive contains an absolute path."));
    if (entry.contains(QLatin1Char('\\')))
        return reject(QStringLiteral("The archive contains Windows-style traversal paths."));
    if (entry.size() > 2 && entry.at(1) == QLatin1Char(':'))
        return reject(QStringLiteral("The archive contains a drive-qualified path."));
    const QStringList parts = entry.split(QLatin1Char('/'));
    for (const QString& part : parts) {
        if (part.isEmpty() || part == QLatin1String("."))
            continue;
        if (part == QLatin1String(".."))
            return reject(QStringLiteral("The archive contains a parent-directory traversal path."));
        if (part.startsWith(QStringLiteral("~")))
            return reject(QStringLiteral("The archive contains a home-directory path."));
    }
    return true;
}

bool Archive::createZip(const QString& zipPath, const QString& sourceDirectory, QStringList* skipped,
                        QString* error)
{
    QFileInfo sourceInfo(sourceDirectory);
    if (!sourceInfo.isDir()) {
        if (error)
            *error = QStringLiteral("The folder to archive does not exist.");
        return false;
    }
    QFile::remove(zipPath);
    mz_zip_archive archive;
    memset(&archive, 0, sizeof(archive));
    const QByteArray zipName = QFile::encodeName(zipPath);
    if (!mz_zip_writer_init_file(&archive, zipName.constData(), 0)) {
        if (error)
            *error = QStringLiteral("Unable to create the ZIP file.");
        return false;
    }

    const QDir root(sourceDirectory);
    QDirIterator iterator(sourceDirectory, QDir::AllEntries | QDir::NoDotAndDotDot | QDir::Hidden,
                          QDirIterator::Subdirectories);
    bool ok = true;
    while (iterator.hasNext()) {
        const QString path = iterator.next();
        const QFileInfo info = iterator.fileInfo();
        const QString relative = root.relativeFilePath(path);
        if (info.isSymLink()) {
            if (skipped)
                skipped->append(relative);
            continue;
        }
        if (relative.startsWith(QStringLiteral("cache/")) || relative == QLatin1String("cache"))
            continue;
        if (info.isDir()) {
            const QByteArray entry = (relative + QLatin1Char('/')).toUtf8();
            mz_zip_writer_add_mem(&archive, entry.constData(), "", 0, MZ_NO_COMPRESSION);
            continue;
        }
        if (!info.isFile())
            continue;
        if (info.size() > kMaxEntryBytes) {
            if (skipped)
                skipped->append(relative);
            continue;
        }
        const QByteArray entry = relative.toUtf8();
        const QByteArray file = QFile::encodeName(path);
        if (!mz_zip_writer_add_file(&archive, entry.constData(), file.constData(), nullptr, 0,
                                    MZ_BEST_COMPRESSION)) {
            ok = false;
            if (error)
                *error = QStringLiteral("Unable to add %1 to the archive: %2").arg(relative, zipError(&archive));
            break;
        }
    }

    if (ok && !mz_zip_writer_finalize_archive(&archive)) {
        ok = false;
        if (error)
            *error = QStringLiteral("Unable to finalize the archive.");
    }
    mz_zip_writer_end(&archive);
    if (!ok)
        QFile::remove(zipPath);
    return ok;
}

QStringList Archive::entries(const QString& zipPath, QString* error)
{
    QStringList names;
    mz_zip_archive archive;
    memset(&archive, 0, sizeof(archive));
    const QByteArray name = QFile::encodeName(zipPath);
    if (!mz_zip_reader_init_file(&archive, name.constData(), 0)) {
        if (error)
            *error = QStringLiteral("Unable to open the ZIP file.");
        return names;
    }
    const mz_uint count = mz_zip_reader_get_num_files(&archive);
    if (count > static_cast<mz_uint>(kMaxEntries)) {
        if (error)
            *error = QStringLiteral("The archive contains too many entries.");
        mz_zip_reader_end(&archive);
        return names;
    }
    for (mz_uint index = 0; index < count; ++index) {
        char buffer[2048];
        const mz_uint length = mz_zip_reader_get_filename(&archive, index, buffer, sizeof(buffer));
        if (length > 0)
            names.append(QString::fromUtf8(buffer, static_cast<int>(length > 0 ? length - 1 : 0)));
    }
    mz_zip_reader_end(&archive);
    return names;
}

bool Archive::extractZip(const QString& zipPath, const QString& destinationDirectory, QString* error,
                         qint64 maxTotalBytes)
{
    mz_zip_archive archive;
    memset(&archive, 0, sizeof(archive));
    const QByteArray zipName = QFile::encodeName(zipPath);
    if (!mz_zip_reader_init_file(&archive, zipName.constData(), 0)) {
        if (error)
            *error = QStringLiteral("Unable to open the ZIP file.");
        return false;
    }
    const mz_uint count = mz_zip_reader_get_num_files(&archive);
    if (count > static_cast<mz_uint>(kMaxEntries)) {
        if (error)
            *error = QStringLiteral("The archive contains too many files.");
        mz_zip_reader_end(&archive);
        return false;
    }

    QDir destination(destinationDirectory);
    if (!QDir().mkpath(destinationDirectory)) {
        if (error)
            *error = QStringLiteral("Unable to create the destination folder.");
        mz_zip_reader_end(&archive);
        return false;
    }
    const QString canonicalRoot = QFileInfo(destinationDirectory).canonicalFilePath();
    qint64 written = 0;
    bool ok = true;

    for (mz_uint index = 0; index < count && ok; ++index) {
        QByteArray nameBuffer(4096, '\0');
        mz_zip_reader_get_filename(&archive, index, nameBuffer.data(),
                                   static_cast<size_t>(nameBuffer.size()));
        const QString entry = QString::fromUtf8(nameBuffer.constData());
        QString reason;
        if (!isSafeEntryPath(entry, &reason)) {
            if (error)
                *error = reason;
            ok = false;
            break;
        }
        const bool directory = entry.endsWith(QLatin1Char('/'));
        mz_zip_archive_file_stat stat;
        if (!mz_zip_reader_file_stat(&archive, index, &stat)) {
            if (error)
                *error = QStringLiteral("Unable to inspect an archive entry.");
            ok = false;
            break;
        }
#if defined(Q_OS_UNIX)
        if (!directory && (stat.m_external_attr >> 16 & 0170000) == 0120000) {
            if (error)
                *error = QStringLiteral("The archive contains a symbolic link, which is not allowed.");
            ok = false;
            break;
        }
#endif
        if (stat.m_comp_size == 0xFFFFFFFFu || stat.m_uncomp_size == 0xFFFFFFFFu) {
            if (error)
                *error = QStringLiteral("The archive uses an unsupported ZIP64 entry.");
            ok = false;
            break;
        }
        if (stat.m_uncomp_size > static_cast<mz_uint64>(kMaxEntryBytes)
            || written + static_cast<qint64>(stat.m_uncomp_size) > maxTotalBytes) {
            if (error)
                *error = QStringLiteral("The archive expands beyond the allowed size.");
            ok = false;
            break;
        }
        const QString target = destination.filePath(entry);
        const QString cleanTarget = QDir::cleanPath(target);
        if (!directory) {
            const QString parent = QFileInfo(cleanTarget).absolutePath();
            if (!QDir().mkpath(parent)) {
                if (error)
                    *error = QStringLiteral("Unable to create folders from the archive.");
                ok = false;
                break;
            }
            const QString canonicalParent = QFileInfo(parent).canonicalFilePath();
            if (!canonicalParent.startsWith(canonicalRoot + QLatin1Char('/')) && canonicalParent != canonicalRoot) {
                if (error)
                    *error = QStringLiteral("The archive attempts to write outside the destination folder.");
                ok = false;
                break;
            }
            if (QFileInfo(cleanTarget).isSymLink()) {
                if (error)
                    *error = QStringLiteral("The archive targets an existing symbolic link.");
                ok = false;
                break;
            }
            QByteArray data;
            data.resize(static_cast<int>(stat.m_uncomp_size));
            if (!data.isEmpty()
                && !mz_zip_reader_extract_to_mem(&archive, index, data.data(),
                                                 static_cast<size_t>(data.size()), 0)) {
                if (error)
                    *error = QStringLiteral("Unable to extract %1.").arg(entry);
                ok = false;
                break;
            }
            if (!writeFileAtomically(cleanTarget, data)) {
                if (error)
                    *error = QStringLiteral("Unable to write %1.").arg(entry);
                ok = false;
                break;
            }
            written += data.size();
        } else {
            if (!QDir().mkpath(cleanTarget)) {
                if (error)
                    *error = QStringLiteral("Unable to create folders from the archive.");
                ok = false;
                break;
            }
        }
    }
    mz_zip_reader_end(&archive);
    if (!ok)
        Logger::warning(QStringLiteral("archive"), QStringLiteral("Rejected an archive during extraction."));
    return ok;
}

bool Archive::readEntry(const QString& zipPath, const QString& entry, QByteArray* data, QString* error,
                        qint64 maxBytes)
{
    mz_zip_archive archive;
    memset(&archive, 0, sizeof(archive));
    const QByteArray zipName = QFile::encodeName(zipPath);
    if (!mz_zip_reader_init_file(&archive, zipName.constData(), 0)) {
        if (error)
            *error = QStringLiteral("Unable to open the ZIP file.");
        return false;
    }
    const int index = mz_zip_reader_locate_file(&archive, entry.toUtf8().constData(), nullptr, 0);
    if (index < 0) {
        if (error)
            *error = QStringLiteral("The archive does not contain %1.").arg(entry);
        mz_zip_reader_end(&archive);
        return false;
    }
    mz_zip_archive_file_stat stat;
    if (!mz_zip_reader_file_stat(&archive, static_cast<mz_uint>(index), &stat)
        || stat.m_uncomp_size > static_cast<mz_uint64>(maxBytes)) {
        if (error)
            *error = QStringLiteral("The archive entry is too large.");
        mz_zip_reader_end(&archive);
        return false;
    }
    QByteArray result(static_cast<int>(stat.m_uncomp_size), '\0');
    if (!result.isEmpty()
        && !mz_zip_reader_extract_to_mem(&archive, static_cast<mz_uint>(index), result.data(),
                                         static_cast<size_t>(result.size()), 0)) {
        if (error)
            *error = QStringLiteral("Unable to read the archive entry.");
        mz_zip_reader_end(&archive);
        return false;
    }
    mz_zip_reader_end(&archive);
    if (data)
        *data = result;
    return true;
}

} // namespace quanta::desktop