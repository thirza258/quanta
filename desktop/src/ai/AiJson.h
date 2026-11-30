#pragma once

#include <QByteArray>
#include <QJsonObject>
#include <QString>

namespace quanta::desktop::ai::AiJson {

/// Remove reasoning blocks a model emitted around its answer.
///
/// Qwen and DeepSeek-R1 served through Ollama wrap their working in
/// <think>...</think>. The PRD forbids storing or displaying raw reasoning, and
/// leaving it in would also break the JSON parse, so it is dropped before
/// anything else looks at the text. An unterminated block is dropped to the end.
QString stripThinking(const QString& text);

/// Unwrap a ```json ... ``` fence. Models add them even when asked not to.
QString stripFences(const QString& text);

/// Parse one JSON object out of a model reply.
///
/// Strict on purpose: a truncated or trailing-garbage reply is an error rather
/// than something to salvage, because a half-parsed narrative would be shown to
/// a learner as though the model had finished it. Returns false and sets
/// `error` instead of guessing.
bool parseObject(const QString& text, QJsonObject* out, QString* error);

/// sha256 of the canonical form of an object, for cache keys and provenance.
QString hashInput(const QJsonObject& input);

} // namespace quanta::desktop::ai::AiJson
