cmake_minimum_required(VERSION 3.21)

set(QUANTA_DESKTOP_VERSION "1.0.0" CACHE STRING "Quanta Desktop release version")

project(QuantaDesktop
    VERSION ${QUANTA_DESKTOP_VERSION}
    DESCRIPTION "Quanta native desktop application"
    LANGUAGES C CXX
)

option(QUANTA_BUILD_UI "Build the Quanta Desktop executable and UI" ON)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)
set(CMAKE_INCLUDE_CURRENT_DIR ON)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set(CMAKE_BUILD_TYPE RelWithDebInfo CACHE STRING "Build type" FORCE)
endif()

list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/cmake")

# Qt's WrapOpenGL looks for OpenGL::GL. CMake 4.x can find GLVND (OpenGL::OpenGL)
# without creating the legacy target, so provide the alias before Qt6 is found.
if(UNIX AND NOT APPLE)
    find_package(OpenGL COMPONENTS OpenGL QUIET)
    if(NOT TARGET OpenGL::GL AND TARGET OpenGL::OpenGL)
        add_library(OpenGL::GL INTERFACE IMPORTED)
        target_link_libraries(OpenGL::GL INTERFACE OpenGL::OpenGL)
    endif()
endif()

find_package(Qt6 6.5 REQUIRED COMPONENTS
    Core
    Gui
    Widgets
    Network
    Concurrent
    Sql
)

if(UNIX AND NOT APPLE)
    find_package(Qt6 REQUIRED COMPONENTS DBus)
endif()

include(CTest)
if(BUILD_TESTING)
    find_package(Qt6 REQUIRED COMPONENTS Test)
endif()

qt_standard_project_setup()

find_package(Threads REQUIRED)

# ---------------------------------------------------------------------------
# The existing C++17 simulator engine. It is portable to GCC/Clang builds;
# MSVC is excluded because the engine's exact-decimal core relies on __int128.
# The desktop falls back to the server simulator on those builds.
# ---------------------------------------------------------------------------
set(QUANTA_ENGINE_AVAILABLE OFF)
if(NOT MSVC)
    set(ENGINE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../backend/engine")
    set(ENGINE_SOURCES
        "${ENGINE_DIR}/src/analytics.cpp"
        "${ENGINE_DIR}/src/auction.cpp"
        "${ENGINE_DIR}/src/calendar.cpp"
        "${ENGINE_DIR}/src/capi.cpp"
        "${ENGINE_DIR}/src/decimal.cpp"
        "${ENGINE_DIR}/src/engine.cpp"
        "${ENGINE_DIR}/src/json.cpp"
        "${ENGINE_DIR}/src/libm.cpp"
        "${ENGINE_DIR}/src/market.cpp"
        "${ENGINE_DIR}/src/numeric.cpp"
        "${ENGINE_DIR}/src/orderbook.cpp"
        "${ENGINE_DIR}/src/rng.cpp"
    )
    add_library(quanta_sim_engine STATIC ${ENGINE_SOURCES})
    target_include_directories(quanta_sim_engine
        PUBLIC "${ENGINE_DIR}/include"
        PRIVATE "${ENGINE_DIR}/src"
    )
    target_compile_features(quanta_sim_engine PRIVATE cxx_std_17)
    target_compile_options(quanta_sim_engine PRIVATE
        $<$<CXX_COMPILER_ID:GNU,Clang,AppleClang>:-ffp-contract=off;-fno-fast-math>
    )
    target_link_libraries(quanta_sim_engine PRIVATE Threads::Threads)
    set(QUANTA_ENGINE_AVAILABLE ON)
endif()

# ---------------------------------------------------------------------------
# Vendored, self-contained ZIP support (miniz, MIT licence).
# ---------------------------------------------------------------------------
add_library(quanta_miniz STATIC
    third_party/miniz/miniz.c
    third_party/miniz/miniz_tdef.c
    third_party/miniz/miniz_tinfl.c
    third_party/miniz/miniz_zip.c
)
target_include_directories(quanta_miniz PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/third_party/miniz")

# ---------------------------------------------------------------------------
# Core services (no widgets). Tests link this library.
# ---------------------------------------------------------------------------
set(QUANTA_CORE_SOURCES
    src/system/JsonUtil.cpp
    src/app/Paths.cpp
    src/api/ApiClient.cpp
    src/api/ApiRequest.cpp
    src/api/ApiResponse.cpp
    src/auth/AuthManager.cpp
    src/auth/CredentialStore.cpp
    src/workspace/Archive.cpp
    src/workspace/WorkspaceManager.cpp
    src/workspace/OfflineStore.cpp
    src/workspace/SyncManager.cpp
    src/courses/CourseService.cpp
    src/simulator/SimulatorService.cpp
    src/simulator/TradingEngineService.cpp
    src/research/ResearchService.cpp
    src/research/Backtester.cpp
    src/labs/LabsModels.cpp
    src/labs/LabsLabels.cpp
    src/labs/LabsMarkdown.cpp
    src/labs/LabsService.cpp
    src/assistant/AssistantService.cpp
    src/ai/AiJson.cpp
    src/ai/AiProvider.cpp
    src/ai/AiProviders.cpp
    src/ai/NewsNarrative.cpp
    src/ai/AiCache.cpp
    src/ai/AiService.cpp
    src/execution/ExecutionManager.cpp
    src/projects/CompilerDetector.cpp
    src/projects/ProjectManager.cpp
    src/datasets/CsvReader.cpp
    src/datasets/DatasetManager.cpp
    src/certificates/CertificateService.cpp
    src/settings/Settings.cpp
    src/notifications/NotificationCenter.cpp
    src/system/Logger.cpp
    src/system/ProcessMetrics.cpp
    src/system/EnvironmentDoctor.cpp
    src/system/CrashRecovery.cpp
    src/system/DeepLink.cpp
    src/system/SingleInstance.cpp
    src/system/UpdateChecker.cpp
)

add_library(quanta_desktop_core STATIC ${QUANTA_CORE_SOURCES})
target_include_directories(quanta_desktop_core PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/src")
target_link_libraries(quanta_desktop_core
    PUBLIC
        Qt6::Core
        Qt6::Gui
        Qt6::Network
        Qt6::Concurrent
        Qt6::Sql
    PRIVATE
        Qt6::Widgets
        Threads::Threads
    PUBLIC
        quanta_miniz
)
if(UNIX AND NOT APPLE)
    target_link_libraries(quanta_desktop_core PRIVATE Qt6::DBus)
endif()
if(APPLE)
    target_link_libraries(quanta_desktop_core PRIVATE "-framework Security")
elseif(WIN32)
    target_link_libraries(quanta_desktop_core PRIVATE advapi32 psapi)
endif()
if(QUANTA_ENGINE_AVAILABLE)
    target_link_libraries(quanta_desktop_core PRIVATE quanta_sim_engine)
    target_compile_definitions(quanta_desktop_core PRIVATE QUANTA_HAVE_ENGINE=1)
endif()
target_compile_definitions(quanta_desktop_core PUBLIC
    QUANTA_DESKTOP_VERSION="${PROJECT_VERSION}"
)

# ---------------------------------------------------------------------------
# UI and application
# ---------------------------------------------------------------------------
set(QUANTA_UI_SOURCES
    src/app/Application.cpp
    src/app/AppController.cpp
    src/ui/MainWindow.cpp
    src/ui/Theme.cpp
    src/ui/IconFactory.cpp
    src/ui/Widgets.cpp
    src/ui/Charts.cpp
    src/ui/CodeEditor.cpp
    src/ui/DashboardPage.cpp
    src/ui/CurriculumPage.cpp
    src/ui/LessonPage.cpp
    src/ui/SimulatorPage.cpp
    src/ui/StrategyLabPage.cpp
    src/ui/ResearchPage.cpp
    src/ui/LabsPage.cpp
    src/ui/ProjectsPage.cpp
    src/ui/DatasetsPage.cpp
    src/ui/CertificatesPage.cpp
    src/ui/AiControlCenterPage.cpp
    src/ui/NewsroomPage.cpp
    src/ui/AssistantPanel.cpp
    src/ui/SettingsDialog.cpp
    src/ui/Dialogs.cpp
)

if(QUANTA_BUILD_UI)
qt_add_executable(QuantaDesktop
    src/main.cpp
    ${QUANTA_UI_SOURCES}
    resources/resources.qrc
)

target_link_libraries(QuantaDesktop
    PRIVATE
        quanta_desktop_core
        Qt6::Widgets
)
if(WIN32)
    target_sources(QuantaDesktop PRIVATE packaging/windows.rc)
    target_include_directories(QuantaDesktop PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/packaging")
endif()
if(APPLE)
    set_source_files_properties(packaging/quanta.icns PROPERTIES MACOSX_PACKAGE_LOCATION "Resources")
    target_sources(QuantaDesktop PRIVATE packaging/quanta.icns)
    set_target_properties(QuantaDesktop PROPERTIES MACOSX_BUNDLE_ICON_FILE quanta.icns)
endif()
target_include_directories(QuantaDesktop PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")

set_target_properties(QuantaDesktop PROPERTIES
    WIN32_EXECUTABLE TRUE
    MACOSX_BUNDLE TRUE
    MACOSX_BUNDLE_GUI_IDENTIFIER "id.nevatal.quanta"
    MACOSX_BUNDLE_BUNDLE_NAME "Quanta"
    MACOSX_BUNDLE_SHORT_VERSION_STRING "${PROJECT_VERSION}"
    MACOSX_BUNDLE_BUNDLE_VERSION "${PROJECT_VERSION}"
    MACOSX_BUNDLE_INFO_PLIST "${CMAKE_CURRENT_SOURCE_DIR}/packaging/Info.plist.in"
)

if(APPLE)
    target_link_libraries(QuantaDesktop PRIVATE "-framework Security")
elseif(WIN32)
    target_link_libraries(QuantaDesktop PRIVATE advapi32 userenv)
else()
    target_link_libraries(QuantaDesktop PRIVATE ${CMAKE_DL_LIBS})
endif()

if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    target_compile_options(quanta_desktop_core PRIVATE -Wall -Wextra -Wpedantic)
    target_compile_options(QuantaDesktop PRIVATE -Wall -Wextra -Wpedantic)
endif()

install(TARGETS QuantaDesktop
    BUNDLE DESTINATION .
    RUNTIME DESTINATION bin
)
install(FILES packaging/quanta.desktop DESTINATION share/applications)
install(FILES packaging/quanta.png DESTINATION share/icons/hicolor/256x256/apps RENAME quanta.png)
endif()

# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
if(BUILD_TESTING)
    add_executable(quanta_desktop_tests
        tests/unit/test_core.cpp
    )
    target_link_libraries(quanta_desktop_tests PRIVATE quanta_desktop_core Qt6::Test)
    target_include_directories(quanta_desktop_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
    add_test(NAME quanta_desktop_tests COMMAND quanta_desktop_tests)
    set_tests_properties(quanta_desktop_tests PROPERTIES
        ENVIRONMENT "QT_QPA_PLATFORM=offscreen"
        TIMEOUT 120
    )

    # The AI suite runs entirely offline against a stub transport, so it needs
    # no provider, no key and no network. ctest discovers it alongside the core
    # suite, which is how CI invokes both.
    add_executable(quanta_desktop_ai_tests
        tests/unit/test_ai.cpp
    )
    target_link_libraries(quanta_desktop_ai_tests PRIVATE quanta_desktop_core Qt6::Test)
    target_include_directories(quanta_desktop_ai_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
    add_test(NAME quanta_desktop_ai_tests COMMAND quanta_desktop_ai_tests)
    set_tests_properties(quanta_desktop_ai_tests PROPERTIES
        ENVIRONMENT "QT_QPA_PLATFORM=offscreen"
        TIMEOUT 120
    )

    # The read-only lab views (M13): parsing of real backend responses, the
    # labels each view shows and its "Open on the web" link. Fixtures under
    # tests/fixtures/labs are trimmed copies of real API responses.
    add_executable(quanta_desktop_labs_tests
        tests/unit/test_labs.cpp
    )
    target_link_libraries(quanta_desktop_labs_tests PRIVATE quanta_desktop_core Qt6::Test)
    target_include_directories(quanta_desktop_labs_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
    target_compile_definitions(quanta_desktop_labs_tests PRIVATE
        QUANTA_LABS_FIXTURES="${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures/labs"
    )
    add_test(NAME quanta_desktop_labs_tests COMMAND quanta_desktop_labs_tests)
    set_tests_properties(quanta_desktop_labs_tests PROPERTIES
        ENVIRONMENT "QT_QPA_PLATFORM=offscreen"
        TIMEOUT 120
    )

    # The theme is the one part of the UI worth testing without a window: it
    # proves that what the application paints is what the web's tokens say.
    add_executable(quanta_desktop_theme_tests
        tests/unit/test_theme.cpp
        src/ui/Theme.cpp
    )
    target_link_libraries(quanta_desktop_theme_tests
        PRIVATE quanta_desktop_core Qt6::Widgets Qt6::Test)
    target_include_directories(quanta_desktop_theme_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
    add_test(NAME quanta_desktop_theme_tests COMMAND quanta_desktop_theme_tests)
    set_tests_properties(quanta_desktop_theme_tests PROPERTIES
        ENVIRONMENT "QT_QPA_PLATFORM=offscreen"
        TIMEOUT 120
    )

    # src/ui/DesignTokens.h is generated from the web's tokens.css and committed,
    # so building never needs Python. This test is what stops the two products
    # drifting apart: it regenerates the header in memory and fails if either
    # side was changed without the other.
    find_package(Python3 COMPONENTS Interpreter)
    if(Python3_Interpreter_FOUND)
        add_test(NAME quanta_desktop_token_drift
            COMMAND "${Python3_EXECUTABLE}" -I
                "${CMAKE_CURRENT_SOURCE_DIR}/tools/generate_design_tokens.py"
                --check
                --tokens "${CMAKE_CURRENT_SOURCE_DIR}/../frontend/src/styles/tokens.css"
                --output "${CMAKE_CURRENT_SOURCE_DIR}/src/ui/DesignTokens.h"
        )
        set_tests_properties(quanta_desktop_token_drift PROPERTIES TIMEOUT 60)
    else()
        # Loudly, not silently: a suite that quietly drops this check is worse
        # than one that never had it.
        message(WARNING
            "Python 3 was not found, so the design-token drift test will not run. "
            "The desktop may be built from a DesignTokens.h that no longer matches "
            "frontend/src/styles/tokens.css.")
    endif()
endif()

# ---------------------------------------------------------------------------
# Packaging helpers
# ---------------------------------------------------------------------------
if(WIN32)
    set(QUANTA_DEPLOY_TOOL "${QT6_INSTALL_PREFIX}/${QT6_INSTALL_BINS}/windeployqt")
elseif(APPLE)
    set(QUANTA_DEPLOY_TOOL "${QT6_INSTALL_PREFIX}/${QT6_INSTALL_BINS}/macdeployqt")
endif()