#pragma once

#include <QtGlobal>

namespace quanta::desktop {

struct ProcessSample
{
    bool valid = false;
    qint64 rssBytes = 0;
    int threads = 0;
    qint64 cpuTicks = 0;
    qint64 sampledAtMs = 0;
};

class ProcessMetrics
{
public:
    static ProcessSample sample(qint64 pid);
    static qint64 totalMemoryBytes();
    static int cpuCount();
    static qint64 diskFreeBytes(const QString& path);
};

} // namespace quanta::desktop