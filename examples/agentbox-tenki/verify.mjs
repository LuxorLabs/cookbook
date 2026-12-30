import * as plugin from "@luxorai/agentbox-provider";
import { LuxorSandbox, stdoutText } from "@luxorai/sandbox";
import { readFileSync } from "node:fs";
import { homedir } from "node:os";

const cfg = (key) => {
	for (const dir of ["luxor", "tenki"]) {
		try {
			const c = readFileSync(`${homedir()}/.config/${dir}/config.yaml`, "utf8");
			const value = c.match(new RegExp(`^${key}:\\s*(.+)$`, "m"))?.[1]?.trim();
			if (value) return value;
		} catch {
			/* no config in this folder */
		}
	}
	return "";
};

const env = (name) => process.env[`LUXOR_${name}`] || process.env[`TENKI_${name}`];
const authToken = env("AUTH_TOKEN") || env("API_KEY") || cfg("auth_token");
const workspaceId = env("WORKSPACE_ID") || cfg("current_workspace_id") || undefined;
if (!authToken) {
	console.error("No token. Set LUXOR_AUTH_TOKEN, or run `luxor login`.");
	process.exit(1);
}

const REQUIRED = ["create", "start", "reconnect", "pause", "resume", "stop", "destroy", "exec", "buildAttach"];

let sandbox;
try {
	const provider = plugin.providerModule?.provider;
	if (plugin.PROVIDER_NAME !== "luxor") throw new Error(`PROVIDER_NAME is ${JSON.stringify(plugin.PROVIDER_NAME)}`);
	if (plugin.SDK_API_VERSION !== 4) throw new Error(`SDK_API_VERSION is ${plugin.SDK_API_VERSION}, current AgentBox loads only v4`);
	if (provider?.name !== "luxor") throw new Error(`providerModule.provider.name is ${JSON.stringify(provider?.name)}`);
	const missing = REQUIRED.filter((k) => typeof provider?.[k] !== "function");
	if (typeof provider?.checkpoint?.create !== "function") missing.push("checkpoint.create");
	if (missing.length) throw new Error(`providerModule.provider missing members: ${missing.join(", ")}`);

	const luxor = new LuxorSandbox({ authToken });
	sandbox = await luxor.createAndWait({ cpuCores: 1, memoryMb: 1024, workspaceId });

	const r = await sandbox.exec("sh", { args: ["-c", 'echo "box $(python3 -c \'print(6*7)\')"'] });
	if (!(r.exitCode === 0 && stdoutText(r).trim() === "box 42")) {
		throw new Error(`exec: exit ${r.exitCode}, stdout ${JSON.stringify(stdoutText(r))}`);
	}

	await sandbox.writeFile("workspace-note.txt", "agentbox workspace file\n");
	const back = new TextDecoder().decode(await sandbox.readFile("workspace-note.txt"));
	if (back !== "agentbox workspace file\n") throw new Error(`file round-trip mismatch: ${JSON.stringify(back)}`);

	console.log("✓ agentbox-tenki: plugin exposes the SDK v4 luxor provider → live boot → exec (box 42) → file round-trip → dispose");
} catch (e) {
	console.error("✗ " + (e?.message ?? e));
	process.exitCode = 1;
} finally {
	if (sandbox) {
		try {
			await sandbox[Symbol.asyncDispose]();
		} catch {
			/* self-reaps via idle/lifetime caps */
		}
	}
}
