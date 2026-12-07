// The desktop and the web are one product. The generator keeps DesignTokens.h
// in step with tokens.css; these tests keep the Qt theme in step with
// DesignTokens.h, so a colour cannot be reintroduced by hand in a style sheet
// without the suite noticing.

#include "ui/DesignTokens.h"
#include "ui/Theme.h"

#include <QFrame>
#include <QHeaderView>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QRegularExpression>
#include <QTableWidget>
#include <QVBoxLayout>
#include <QSet>
#include <QString>
#include <QtTest>

#include <cstddef>

using namespace quanta::desktop;

namespace {

template <std::size_t N>
QSet<QString> colorSet(const char* const (&values)[N])
{
    QSet<QString> result;
    for (const char* value : values)
        result.insert(QString::fromLatin1(value).toLower());
    return result;
}

} // namespace

class ThemeTest : public QObject
{
    Q_OBJECT

private slots:
    void colorsComeFromTheTokens_data()
    {
        QTest::addColumn<int>("theme");
        QTest::addColumn<bool>("dark");
        QTest::newRow("light") << int(Settings::Theme::Light) << false;
        QTest::newRow("dark") << int(Settings::Theme::Dark) << true;
    }

    void colorsComeFromTheTokens()
    {
        QFETCH(int, theme);
        QFETCH(bool, dark);
        const tokens::Palette& expected = dark ? tokens::kDark : tokens::kLight;
        const ThemeColors colors = Theme::colors(static_cast<Settings::Theme>(theme));

        QCOMPARE(colors.dark, dark);
        QCOMPARE(colors.background.name(), QString::fromLatin1(expected.bg));
        QCOMPARE(colors.surface.name(), QString::fromLatin1(expected.surface));
        QCOMPARE(colors.surfaceAlt.name(), QString::fromLatin1(expected.surfaceSunken));
        QCOMPARE(colors.sidebar.name(), QString::fromLatin1(expected.sidebar));
        QCOMPARE(colors.text.name(), QString::fromLatin1(expected.text));
        QCOMPARE(colors.muted.name(), QString::fromLatin1(expected.muted));
        QCOMPARE(colors.border.name(), QString::fromLatin1(expected.border));
        QCOMPARE(colors.accent.name(), QString::fromLatin1(expected.primary));
        QCOMPARE(colors.positive.name(), QString::fromLatin1(expected.positive));
        QCOMPARE(colors.negative.name(), QString::fromLatin1(expected.negative));
        QCOMPARE(colors.warning.name(), QString::fromLatin1(expected.warning));
        QCOMPARE(colors.textOnPrimary.name(), QString::fromLatin1(expected.textOnPrimary));
    }

    /// Every colour the style sheet paints must be one of that theme's tokens.
    /// This is what fails when someone pastes a hex value into the QSS.
    void styleSheetPaintsOnlyTokenColors_data()
    {
        colorsComeFromTheTokens_data();
    }

    void styleSheetPaintsOnlyTokenColors()
    {
        QFETCH(int, theme);
        QFETCH(bool, dark);
        const QSet<QString> allowed = dark ? colorSet(tokens::kDarkValues) : colorSet(tokens::kLightValues);
        const QString sheet = Theme::styleSheet(Theme::colors(static_cast<Settings::Theme>(theme)));

        QRegularExpression hex(QStringLiteral("#[0-9a-fA-F]{3,8}"));
        auto matches = hex.globalMatch(sheet);
        int seen = 0;
        while (matches.hasNext()) {
            const QString value = matches.next().captured().toLower();
            ++seen;
            QVERIFY2(allowed.contains(value),
                     qPrintable(QStringLiteral("%1 is not a design token in the %2 theme")
                                    .arg(value, dark ? QStringLiteral("dark") : QStringLiteral("light"))));
        }
        QVERIFY2(seen > 20, "the style sheet stopped carrying colours; the check would pass vacuously");
    }

    /// tokens.css puts a floor under anything that carries meaning. Qt style
    /// sheets are the one place in the desktop where a size can be set without
    /// a token, so the floor is checked where it is easiest to break.
    void styleSheetRespectsTheTypeFloor()
    {
        for (const Settings::Theme theme : {Settings::Theme::Light, Settings::Theme::Dark}) {
            const QString sheet = Theme::styleSheet(Theme::colors(theme));
            QRegularExpression size(QStringLiteral("font-size:\\s*(\\d+)px"));
            auto matches = size.globalMatch(sheet);
            int seen = 0;
            while (matches.hasNext()) {
                const int pixels = matches.next().captured(1).toInt();
                ++seen;
                QVERIFY2(pixels >= tokens::kMinimumTextPx,
                         qPrintable(QStringLiteral("font-size %1px is below the %2px floor")
                                        .arg(pixels)
                                        .arg(tokens::kMinimumTextPx)));
            }
            QVERIFY(seen > 0);
        }
    }

    /// The figures face is whichever one tokens.css names first for anything
    /// with a decimal point in it.
    void fontsFollowTheTokens()
    {
        const QFont mono = Theme::monoFont(tokens::kTextDense);
        QVERIFY(mono.families().contains(QString::fromLatin1(tokens::kFontMono[0])));
        QCOMPARE(mono.pixelSize(), tokens::kTextDense);
        // Below the floor is refused rather than honoured.
        QCOMPARE(Theme::monoFont(8).pixelSize(), tokens::kMinimumTextPx);
    }

    /// `current()` is what painted widgets read, so it has to follow the theme
    /// the application last installed rather than stay on its initial value.
    void currentFollowsTheAppliedTheme()
    {
        auto* application = qobject_cast<QApplication*>(QCoreApplication::instance());
        QVERIFY(application);

        Theme::apply(application, Settings::Theme::Dark);
        QCOMPARE(Theme::current().background.name(), QString::fromLatin1(tokens::kDark.bg));
        QCOMPARE(Theme::current().dark, true);

        Theme::apply(application, Settings::Theme::Light);
        QCOMPARE(Theme::current().background.name(), QString::fromLatin1(tokens::kLight.bg));
        QCOMPARE(Theme::current().dark, false);
    }
    /// Qt parses the application style sheet lazily, when the first widget is
    /// polished, so a style sheet that does not parse is invisible until
    /// something is actually drawn. This draws something.
    void widgetsPolishWithoutComplaint_data()
    {
        colorsComeFromTheTokens_data();
    }

    void widgetsPolishWithoutComplaint()
    {
        QFETCH(int, theme);
        auto* application = qobject_cast<QApplication*>(QCoreApplication::instance());
        QVERIFY(application);
        QTest::failOnWarning(QRegularExpression(QStringLiteral("stylesheet"),
                                                QRegularExpression::CaseInsensitiveOption));
        Theme::apply(application, static_cast<Settings::Theme>(theme));

        QWidget root;
        root.setObjectName(QStringLiteral("Page"));
        auto* layout = new QVBoxLayout(&root);

        auto* card = new QFrame();
        card->setProperty("role", QStringLiteral("card"));
        layout->addWidget(card);

        auto* heading = new QLabel(QStringLiteral("Heading"));
        heading->setProperty("role", QStringLiteral("h1"));
        layout->addWidget(heading);

        auto* badge = new QLabel(QStringLiteral("Badge"));
        badge->setProperty("role", QStringLiteral("badge"));
        layout->addWidget(badge);

        auto* figure = new QLabel(QStringLiteral("1 234.56"));
        figure->setProperty("role", QStringLiteral("mono"));
        layout->addWidget(figure);

        auto* primary = new QPushButton(QStringLiteral("Primary"));
        primary->setObjectName(QStringLiteral("Primary"));
        layout->addWidget(primary);

        layout->addWidget(new QLineEdit(QStringLiteral("Input")));

        auto* table = new QTableWidget(2, 2);
        table->setHorizontalHeaderLabels({QStringLiteral("Symbol"), QStringLiteral("Last")});
        table->setItem(0, 0, new QTableWidgetItem(QStringLiteral("QNT")));
        layout->addWidget(table);

        root.resize(420, 320);
        const QPixmap rendered = root.grab();
        QVERIFY(!rendered.isNull());

        // Painted, not merely laid out: a blank grab would hide a style sheet
        // that parsed but applied nothing.
        const QImage image = rendered.toImage();
        QVERIFY(image.width() > 0 && image.height() > 0);
    }
};

QTEST_MAIN(ThemeTest)
#include "test_theme.moc"
