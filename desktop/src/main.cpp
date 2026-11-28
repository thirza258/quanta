#include "app/Application.h"
#include "system/Logger.h"
#include "ui/IconFactory.h"

#include <QApplication>
#include <QDir>
#include <QLocale>
#include <QMessageBox>
#include <QTextStream>
#include <QTranslator>

int main(int argc, char* argv[])
{
    QApplication application(argc, argv);
    QApplication::setApplicationName(QStringLiteral("Quanta"));
    QApplication::setOrganizationName(QStringLiteral("Quanta"));
    QApplication::setOrganizationDomain(QStringLiteral("quant.nevatal.id"));
    QApplication::setApplicationVersion(QStringLiteral(QUANTA_DESKTOP_VERSION));
    QApplication::setApplicationDisplayName(QStringLiteral("Quanta"));
    QApplication::setWindowIcon(quanta::desktop::IconFactory::appIcon());

    if (application.arguments().contains(QStringLiteral("--version"))) {
        QTextStream(stdout) << "Quanta Desktop " << QUANTA_DESKTOP_VERSION << '\n';
        return 0;
    }

    quanta::desktop::Logger::install();

    auto* translator = new QTranslator(&application);
    const QString locale = QLocale::system().name();
    const QString translationDirectory =
        QDir(QCoreApplication::applicationDirPath()).filePath(QStringLiteral("translations"));
    if (translator->load(QStringLiteral("quanta_") + locale, translationDirectory)
        || translator->load(QStringLiteral("quanta_") + locale.left(2), translationDirectory)) {
        application.installTranslator(translator);
    }

    quanta::desktop::Application quanta(application);
    QString error;
    if (!quanta.start(application.arguments(), &error)) {
        if (quanta.forwardedToRunningInstance())
            return 0;
        quanta::desktop::Logger::error(QStringLiteral("app"),
                                       QStringLiteral("Quanta Desktop failed to start."),
                                       {{QStringLiteral("reason"), error}});
        QMessageBox::critical(nullptr, QStringLiteral("Quanta Desktop"),
                              error.isEmpty() ? QStringLiteral("Quanta Desktop could not start.")
                                              : error);
        return 1;
    }
    return application.exec();
}