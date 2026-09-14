"use strict";
// Vendored wire helpers for the unoSDK JavaScript starter (Node stdlib only).
// Mirrors the organizer protocol 1.0: builders, message validation, and the
// published resource bounds. See src/schemas/*.json for the authoritative
// wire contract and VENDOR.json (sibling of schemas/) for the source revision.

const PROTOCOL_VERSION = "1.0";
const MAX_PROTOCOL_LINE = 4 * 1024 * 1024; // 4 MiB per message
const MAX_CHECKPOINT = 1024 * 1024; // 1 MiB serialized agent_state

const ORGANIZER_MSGS = new Set(["initialize", "act", "game_over"]);

function checkpointSize(value) {
  if (value === null || value === undefined) return 0;
  return Buffer.byteLength(JSON.stringify(value), "utf8");
}

function isCheckpointOk(value) {
  if (value === null || value === undefined) return true;
  try {
    return checkpointSize(value) <= MAX_CHECKPOINT;
  } catch {
    return false;
  }
}

function buildReady(requestId, agentState) {
  return { type: "ready", request_id: requestId, agent_state: agentState ?? null };
}

function buildAction(requestId, actionId, agentState) {
  return {
    type: "action",
    request_id: requestId,
    action_id: actionId,
    agent_state: agentState === undefined ? null : agentState,
  };
}

function buildDone(requestId) {
  return { type: "done", request_id: requestId };
}

function validateOrganizerMessage(msg) {
  if (typeof msg !== "object" || msg === null) return "message must be an object";
  if (!ORGANIZER_MSGS.has(msg.type)) return "unknown organizer message type";
  for (const key of ["protocol_version", "request_id", "game_id"]) {
    if (typeof msg[key] !== "string" || !msg[key]) return `missing or invalid ${key}`;
  }
  if (msg.protocol_version !== PROTOCOL_VERSION) return "unsupported protocol version";
  if (msg.type === "initialize") {
    if (![0, 1, 2, 3].includes(msg.seat)) return "invalid seat";
  } else if (msg.type === "act") {
    if (typeof msg.observation !== "object" || msg.observation === null) {
      return "act requires observation";
    }
    if ("agent_state" in msg && !isCheckpointOk(msg.agent_state)) {
      return "oversized agent_state";
    }
  } else if (msg.type === "game_over" && (typeof msg.outcome !== "object" || msg.outcome === null)) {
    return "game_over requires outcome";
  }
  return null;
}

module.exports = {
  PROTOCOL_VERSION,
  MAX_PROTOCOL_LINE,
  MAX_CHECKPOINT,
  buildReady,
  buildAction,
  buildDone,
  validateOrganizerMessage,
  isCheckpointOk,
};
