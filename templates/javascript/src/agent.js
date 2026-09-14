#!/usr/bin/env node
"use strict";
// unoSDK JavaScript starter entrypoint (Node standard library only).
//
// Usage:
//   node src/agent.js          # speaks newline-JSON on stdin/stdout
//
// EDIT selectAction below to change how moves are picked. The adapter loop at
// the bottom handles initialization, request IDs, JSON serialization,
// flushing, checkpoints, terminal acknowledgements, and stderr logging --
// stdout stays protocol-only.

const readline = require("readline");
const protocol = require("./protocol");

/**
 * Choose a playable action when one exists, else the first legal action.
 *
 * @param {object} observation - your hand (local h refs), hand sizes, top
 *   discard, active colour, pile sizes, public history, and explicit
 *   request-scoped legal_actions (a0.. in canonical order; a0 always legal).
 * @param {*} agentState - your last accepted checkpoint (or null/undefined).
 * @returns {{action_id: string, agentState: *}} one legal action id plus the
 *   new checkpoint (null/undefined keeps the previous one; must stay JSON
 *   and under 1 MiB). Your process may restart at any time, so anything you
 *   need later must be rebuildable from observation.history + the checkpoint.
 */
function selectAction(observation, agentState) {
  const legal = (observation && observation.legal_actions) || [];
  const play = legal.find((a) => a.type === "play");
  const chosen = play || legal[0];
  if (!chosen) {
    throw new Error("selectAction: no legal actions");
  }
  return { action_id: chosen.action_id, agentState: agentState ?? null };
}

function log(...parts) {
  process.stderr.write(parts.join(" ") + "\n");
}

function send(obj) {
  const line = JSON.stringify(obj);
  if (Buffer.byteLength(line, "utf8") > protocol.MAX_PROTOCOL_LINE) {
    throw new Error("protocol message exceeds 4 MiB line limit");
  }
  process.stdout.write(line + "\n");
}

function runAgent() {
  const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  rl.on("line", (raw) => {
    const line = raw.trim();
    if (!line) return;
    let msg;
    try {
      msg = JSON.parse(line);
    } catch {
      log("agent: ignoring non-JSON input line");
      return;
    }
    const err = protocol.validateOrganizerMessage(msg);
    if (err !== null) {
      log(`agent: invalid organizer message: ${err}`);
      return;
    }
    try {
      if (msg.type === "initialize") {
        send(protocol.buildReady(msg.request_id, null));
      } else if (msg.type === "act") {
        const { action_id, agentState } = selectAction(
          msg.observation, msg.agent_state ?? null
        );
        if (typeof action_id !== "string") {
          log("agent: selectAction must return a string action_id");
          process.exit(1);
        }
        if (agentState !== null && agentState !== undefined
            && !protocol.isCheckpointOk(agentState)) {
          log("agent: checkpoint exceeds 1 MiB; failing this response");
          process.exit(1);
        }
        send(protocol.buildAction(msg.request_id, action_id, agentState ?? null));
      } else if (msg.type === "game_over") {
        // Acknowledge, then exit: the organizer keeps stdin open, which would
        // otherwise hold the event loop alive after rl.close(). Flush stdout
        // first so done is never truncated, with a bounded fallback.
        const line = JSON.stringify(protocol.buildDone(msg.request_id)) + "\n";
        rl.close();
        let exited = false;
        const quit = () => {
          if (!exited) {
            exited = true;
            process.exit(0);
          }
        };
        process.stdout.write(line, quit);
        setTimeout(quit, 1000).unref();
      }
    } catch (e) {
      log(`agent: fatal error: ${e && e.stack ? e.stack : e}`);
      process.exit(1);
    }
  });
}

module.exports = { selectAction };

if (require.main === module) {
  runAgent();
}
