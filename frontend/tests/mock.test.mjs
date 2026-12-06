import test from "node:test";
import assert from "node:assert/strict";
import { mockStudioService as service } from "../src/services/mockStudioService.ts";

test("history uses consistent run IDs and never shares review fixtures", async () => {
  const page = await service.getRuns({limit: 50, offset: 0});
  assert.equal(page.items.length, 7);
  assert.deepEqual(service.getRecentRuns(), page.items);
  assert.equal(new Set(page.items.map(r => r.id)).size, 7);
  const robot = service.getWorkspace(page.items[0].id);
  assert.equal(robot.run.id, page.items[0].id);
  assert.equal(robot.rounds.length, 2);
  assert.deepEqual(robot.recentRuns, page.items);
  const other = service.getWorkspace(page.items[1].id);
  assert.equal(other.run.id, page.items[1].id);
  assert.deepEqual(other.rounds, []);
  assert.deepEqual(other.conversation, []);
  assert.equal(other.metrics.preparedModelRequests, null);
  assert.equal(service.getWorkspace("0".repeat(32)), undefined);
});

test("mock starts are validated, isolated, included in history and exclusive", async () => {
  await assert.rejects(service.startRun({subject: "  "}));
  await assert.rejects(service.startRun({subject: "x".repeat(2001)}));
  const run = await service.startRun({subject: "New mock subject"});
  assert.equal(run.status, "queued");
  assert.equal(service.getWorkspace(run.id).run.subject, "New mock subject");
  assert.equal(service.getWorkspace(run.id).rounds[0].status, "pending");
  assert.deepEqual(service.getWorkspace(run.id).conversation, []);
  assert.equal((await service.getRuns({limit: 1, offset: 0})).items[0].id, run.id);
  assert.equal(service.hasActiveRun(), true);
  assert.equal(service.getRecentRuns().length, 8);
  assert.equal(service.getRecentRuns()[0].id, run.id);
  await assert.rejects(service.startRun({subject: "Second run"}));
});
