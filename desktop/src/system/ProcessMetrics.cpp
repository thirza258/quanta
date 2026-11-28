#include "system/ProcessMetrics.h"

#include <QDateTime>
#include <QFile>
#include <QFileInfo>
#include <QStorageInfo>
#include <QString>
#include <QtGlobal>

#if defined(Q_OS_UNIX)
#include <unistd.h>
#endif
#if defined(Q_OS_WIN)
#include <windows.h>
#include <psapi.h>
#elif defined(Q_OS_MACOS)
#include <libproc.h>
#include <sys/proc_info.h>
#endif

namespace quanta::desktop {

ProcessSample ProcessMetrics::sample(qint64 pid)
{
    ProcessSample result;
    result.sampledAtMs = QDateTime::currentMSecsSinceEpoch();
    if (pid <= 0)
        return result;

#if defined(Q_OS_LINUX)
    QFile status(QStringLiteral("/proc/%1/status").arg(pid));
    if (!status.open(QIODevice::ReadOnly))
        return result;
    bool foundResident = false;
    bool foundThreads = false;
    while (!status.atEnd()) {
        const QByteArray line = status.readLine();
        if (line.startsWith("VmRSS:")) {
            const QList<QByteArray> parts = line.simplified().split(' ');
            if (parts.size() >= 2) {
                result.rssBytes = parts.at(1).toLongLong() * 1024;
                foundResident = true;
            }
        } else if (line.startsWith("Threads:")) {
            const QList<QByteArray> parts = line.simplified().split(' ');
            if (parts.size() >= 2)
                result.threads = parts.at(1).toInt();
            foundThreads = true;
        }
    }
    QFile stat(QStringLiteral("/proc/%1/stat").arg(pid));
    if (stat.open(QIODevice::ReadOnly)) {
        const QByteArray data = stat.readAll();
        const int closing = data.lastIndexOf(')');
        if (closing > 0) {
            const QList<QByteArray> fields = data.mid(closing + 2).simplified().split(' ');
            // After the process name: state is field 3; utime=14, stime=15.
            if (fields.size() > 13) {
                result.cpuTicks = fields.at(11).toLongLong() + fields.at(12).toLongLong();
            }
        }
    }
    result.valid = foundResident || foundThreads;
#elif defined(Q_OS_WIN)
    HANDLE process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_VM_READ, FALSE,
                                 static_cast<DWORD>(pid));
    if (!process)
        return result;
    PROCESS_MEMORY_COUNTERS_EX counters{};
    counters.cb = sizeof(counters);
    if (GetProcessMemoryInfo(process, reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&counters),
                             sizeof(counters))) {
        result.rssBytes = static_cast<qint64>(counters.WorkingSetSize);
        result.valid = true;
    }
    FILETIME created, exited, kernel, user;
    if (GetProcessTimes(process, &created, &exited, &kernel, &user)) {
        ULARGE_INTEGER kernelTime, userTime;
        kernelTime.LowPart = kernel.dwLowDateTime;
        kernelTime.HighPart = kernel.dwHighDateTime;
        userTime.LowPart = user.dwLowDateTime;
        userTime.HighPart = user.dwHighDateTime;
        result.cpuTicks = static_cast<qint64>((kernelTime.QuadPart + userTime.QuadPart) / 10000);
        result.valid = true;
    }
    CloseHandle(process);
#elif defined(Q_OS_MACOS)
    proc_taskinfo info{};
    const int bytes = proc_pidinfo(static_cast<int>(pid), PROC_PIDTASKINFO, 0, &info, sizeof(info));
    if (bytes == sizeof(info)) {
        result.rssBytes = static_cast<qint64>(info.pti_resident_size);
        result.threads = static_cast<int>(info.pti_threadnum);
        result.cpuTicks = static_cast<qint64>((info.pti_total_user + info.pti_total_system) / 1000000);
        result.valid = true;
    }
#else
    Q_UNUSED(pid)
#endif
    return result;
}

qint64 ProcessMetrics::totalMemoryBytes()
{
#if defined(Q_OS_LINUX)
    QFile file(QStringLiteral("/proc/meminfo"));
    if (file.open(QIODevice::ReadOnly)) {
        while (!file.atEnd()) {
            const QByteArray line = file.readLine();
            if (line.startsWith("MemTotal:")) {
                const QList<QByteArray> parts = line.simplified().split(' ');
                if (parts.size() >= 2)
                    return parts.at(1).toLongLong() * 1024;
            }
        }
    }
    return 0;
#elif defined(Q_OS_WIN)
    MEMORYSTATUSEX status{};
    status.dwLength = sizeof(status);
    if (GlobalMemoryStatusEx(&status))
        return static_cast<qint64>(status.ullTotalPhys);
    return 0;
#elif defined(Q_OS_MACOS)
    const long long memory = sysconf(_SC_PHYS_PAGES) * sysconf(_SC_PAGE_SIZE);
    return memory > 0 ? memory : 0;
#else
    return 0;
#endif
}

int ProcessMetrics::cpuCount()
{
#if defined(Q_OS_WIN)
    SYSTEM_INFO info{};
    GetSystemInfo(&info);
    return static_cast<int>(info.dwNumberOfProcessors);
#else
    return static_cast<int>(sysconf(_SC_NPROCESSORS_ONLN));
#endif
}

qint64 ProcessMetrics::diskFreeBytes(const QString& path)
{
    const QStorageInfo storage(path);
    return storage.isValid() ? storage.bytesAvailable() : 0;
}

} // namespace quanta::desktop