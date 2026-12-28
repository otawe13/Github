from pathlib import Path

# NEXUS WA production-only patch. Preserve application features and routes.
worker = Path("app/serverless/worker.ts")
source = worker.read_text(encoding="utf-8")

# Supabase's new sb_secret_* API keys are opaque API keys, not JWTs.
# Send them only in apikey; reserve Authorization: Bearer for legacy JWT service_role keys.
old_auth = """  headers.set('apikey', env.SUPABASE_SERVICE_ROLE_KEY);
  headers.set('Authorization', `Bearer ${env.SUPABASE_SERVICE_ROLE_KEY}`);
  headers.set('Content-Type', 'application/json');"""
new_auth = """  headers.set('apikey', env.SUPABASE_SERVICE_ROLE_KEY);
  if (env.SUPABASE_SERVICE_ROLE_KEY.startsWith('eyJ')) {
    headers.set('Authorization', `Bearer ${env.SUPABASE_SERVICE_ROLE_KEY}`);
  } else {
    headers.delete('Authorization');
  }
  headers.set('Content-Type', 'application/json');"""
if old_auth not in source:
    raise SystemExit("Supabase REST auth block changed; refusing unsafe patch")
source = source.replace(old_auth, new_auth)

old_storage_auth = """  const headers = new Headers(init.headers); headers.set('apikey',env.SUPABASE_SERVICE_ROLE_KEY); headers.set('Authorization',`Bearer ${env.SUPABASE_SERVICE_ROLE_KEY}`);
  return fetch"""
new_storage_auth = """  const headers = new Headers(init.headers);
  headers.set('apikey', env.SUPABASE_SERVICE_ROLE_KEY);
  if (env.SUPABASE_SERVICE_ROLE_KEY.startsWith('eyJ')) headers.set('Authorization', `Bearer ${env.SUPABASE_SERVICE_ROLE_KEY}`);
  else headers.delete('Authorization');
  return fetch"""
if old_storage_auth not in source:
    raise SystemExit("Supabase Storage auth block changed; refusing unsafe patch")
source = source.replace(old_storage_auth, new_storage_auth)
old_fetch = "  const response = await fetch(`${env.SUPABASE_URL.replace(/\\/$/, '')}/rest/v1/${path}`, { ...init, headers });"
new_fetch = "  headers.set('Accept', 'application/json');\n  headers.set('User-Agent', 'NEXUS-WA-Server/1.0 (+https://nexus-wa.pages.dev)');\n" + old_fetch + "\n  const cfDiag = response.status === 403 ? `; diagnosticVersion=nexus-403-r2; url=${response.url}; redirected=${response.redirected}; cf-mitigated=${response.headers.get('cf-mitigated') || 'none'}; cf-ray=${response.headers.get('cf-ray') || 'none'}; server=${response.headers.get('server') || 'none'}; content-type=${response.headers.get('content-type') || 'none'}; via=${response.headers.get('via') || 'none'}; retry-after=${response.headers.get('retry-after') || 'none'}` : '';"
if old_fetch not in source:
    raise SystemExit("Supabase REST fetch block changed; refusing client-header patch")
source = source.replace(old_fetch, new_fetch)
old_error_detail = "  if (!response.ok) throw new Error(`Supabase request failed (${response.status}): ${body.slice(0, 300)}`);"
new_error_detail = "  if (!response.ok) throw new Error(`Supabase request failed (${response.status})${cfDiag}: ${body.slice(0, 120)}`);"
if old_error_detail not in source:
    raise SystemExit("Supabase error handler changed; refusing diagnostic patch")
source = source.replace(old_error_detail, new_error_detail)
worker.write_text(source, encoding="utf-8")
old_health = "  if (method === 'GET' && path === 'health') return json({ ok: true, service: 'nexus-wa-serverless', database: Boolean(env.SUPABASE_URL && env.SUPABASE_SERVICE_ROLE_KEY), whatsappCloudConfigured: Boolean(env.WA_CLOUD_API_TOKEN && env.WA_CLOUD_PHONE_NUMBER_ID) });"
new_health = """  if (method === 'GET' && path === 'health') {
    const configured = Boolean(env.SUPABASE_URL && env.SUPABASE_SERVICE_ROLE_KEY && env.SESSION_SECRET);
    if (!configured) return json({ ok:false, service:'nexus-wa-serverless', database:false, configuration:{supabaseUrl:Boolean(env.SUPABASE_URL),supabaseKey:Boolean(env.SUPABASE_SERVICE_ROLE_KEY),sessionSecret:Boolean(env.SESSION_SECRET)} }, 503);
    try {
      await supa(env, 'profiles?select=id&limit=1');
      return json({ ok:true, service:'nexus-wa-serverless', database:true, configuration:{supabaseUrl:true,supabaseKey:true,sessionSecret:true}, whatsappCloudConfigured:Boolean(env.WA_CLOUD_API_TOKEN && env.WA_CLOUD_PHONE_NUMBER_ID) });
    } catch (e) {
      const message = e instanceof Error ? e.message : 'Unknown database error';
      return json({ ok:false, service:'nexus-wa-serverless', database:false, diagnostic:message.slice(0,240), configuration:{supabaseUrl:true,supabaseKey:true,sessionSecret:true} }, 503);
    }
  }"""
if old_health not in source:
    raise SystemExit("Health route changed; no patch applied")
worker.write_text(source.replace(old_health, new_health), encoding="utf-8")

scene = Path("app/src/components/three/NexusCoreScene.tsx")
source = scene.read_text(encoding="utf-8")
old_init = """    const container = mountRef.current;
    if (!container) return;

    const isSoftwareGl = detectSoftwareGl();"""
new_init = """    const container = mountRef.current;
    if (!container) return;

    // Phones use a lightweight static backdrop instead of a continuous WebGL scene.
    const isMobile = window.matchMedia('(max-width: 768px)').matches || /Android|iPhone|iPad/i.test(navigator.userAgent);
    if (isMobile) {
      setWebglError(true);
      return;
    }

    const isSoftwareGl = detectSoftwareGl();"""
if old_init not in source:
    raise SystemExit("3D initialization changed; no patch applied")
source = source.replace(old_init, new_init)
old_fallback = """      <div
        className={`flex items-center justify-center bg-[#05080f] text-slate-400 text-sm ${className}`}
      >
        Interactive 3D view is unavailable on this browser.
      </div>"""
new_fallback = """      <div
        aria-hidden="true"
        className={`relative overflow-hidden bg-[#05080f] ${className}`}
        style={{ backgroundImage: 'radial-gradient(circle at 52% 48%, rgba(8,145,178,.22), transparent 22%), radial-gradient(circle at 50% 50%, rgba(15,23,42,.1), #05080f 68%)' }}
      >
        <div className="absolute left-1/2 top-1/2 h-[min(72vw,360px)] w-[min(72vw,360px)] -translate-x-1/2 -translate-y-1/2 rounded-full border border-cyan-400/20 shadow-[0_0_55px_rgba(34,211,238,.12)]" />
        <div className="absolute left-1/2 top-1/2 h-[min(54vw,270px)] w-[min(54vw,270px)] -translate-x-1/2 -translate-y-1/2 rounded-full border border-amber-300/20" />
        <div className="absolute left-1/2 top-1/2 h-24 w-24 -translate-x-1/2 -translate-y-1/2 rounded-full bg-cyan-400/10 blur-2xl" />
      </div>"""
if old_fallback not in source:
    raise SystemExit("3D fallback changed; no patch applied")
scene.write_text(source.replace(old_fallback, new_fallback), encoding="utf-8")


# Temporary diagnostic: expose owner-bootstrap route source in CI logs (no secrets).
lines = worker.read_text(encoding="utf-8").splitlines()
for i, line in enumerate(lines):
    low = line.lower()
    if any(term in low for term in ("first-owner", "owner/setup", "owner/bootstrap", "setup-owner", "create-owner", "bootstrap")):
        start, end = max(0, i-8), min(len(lines), i+28)
        print(f"\n--- OWNER ROUTE SOURCE lines {start+1}-{end} ---")
        for n in range(start, end):
            print(f"{n+1}: {lines[n]}")


# Diagnostic: list API route branches and their nearby error handlers.
lines = worker.read_text(encoding="utf-8").splitlines()
for i, line in enumerate(lines):
    if "path ===" in line or "path.startsWith" in line or "catch (" in line:
        start, end = max(0, i-3), min(len(lines), i+12)
        print(f"\n--- ROUTE DIAGNOSTIC {start+1}-{end} ---")
        for n in range(start, end):
            print(f"{n+1}: {lines[n]}")


# Print helper implementations (no environment values) for targeted runtime diagnosis.
for n, line in enumerate(worker.read_text(encoding="utf-8").splitlines()[:120], 1):
    print(f"HELPER {n}: {line}")


# Print the final request-handler lines to diagnose the generic Cloudflare Function error.
for n, line in enumerate(worker.read_text(encoding="utf-8").splitlines()[-55:], 1):
    print(f"TAIL {n}: {line}")


# Replace the one-line outer catch by matching the current source line.
current_lines = worker.read_text(encoding="utf-8").splitlines()
for index, line in enumerate(current_lines):
    if "catch (error)" in line and "NEXUS WA serverless request failed" in line:
        current_lines[index:index+1] = [
            "  catch (error) {",
            "    console.error('NEXUS WA serverless request failed', error);",
            "    const diagnostic = error instanceof Error ? error.message : String(error || 'Unknown runtime error');",
            "    return json({ error: 'NEXUS WA request failed.', diagnostic: diagnostic.slice(0, 240) }, 500, headers);",
            "  }"
        ]
        worker.write_text("\n".join(current_lines) + "\n", encoding="utf-8")
        break
else:
    raise SystemExit("Could not locate outer request catch")


# Surface safe server diagnostics to the owner during first-run setup.
api_file = Path("app/src/services/api.ts")
api_source = api_file.read_text(encoding="utf-8")
old_error = """      const json = (await resp.json().catch(() => null)) as { error?: string } | null;
      if (json?.error) errMsg = json.error;"""
new_error = """      const json = (await resp.json().catch(() => null)) as { error?: string; diagnostic?: string } | null;
      if (json?.error) errMsg = json.diagnostic ? json.error + ' (' + json.diagnostic + ')' : json.error;"""
if old_error not in api_source:
    raise SystemExit("API error parser changed; refusing unsafe patch")
api_file.write_text(api_source.replace(old_error, new_error), encoding="utf-8")


# Print only Supabase configuration guards (never print variable values).
for n, line in enumerate(worker.read_text(encoding="utf-8").splitlines(), 1):
    if "Rahasia server Supabase" in line or "SUPABASE_SERVICE_ROLE_KEY" in line or "SUPABASE_URL" in line:
        print(f"SUPABASE CONFIG SOURCE {n}: {line}")

# Redeploy trigger: apply current Cloudflare production environment bindings.

# Redeploy after correcting the Cloudflare Pages production Supabase URL.

# Redeploy after reapplying the verified production Supabase endpoint.

# Fix PBKDF2 iteration limit in Cloudflare Workers WebCrypto.
worker = Path("app/serverless/worker.ts")
source = worker.read_text(encoding="utf-8")
old_hash = """async function passwordHash(password: string, salt?: Uint8Array) {
  const s = salt || crypto.getRandomValues(new Uint8Array(16));
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveBits']);
  const bits = new Uint8Array(await crypto.subtle.deriveBits({ name: 'PBKDF2', salt: s, iterations: 210000, hash: 'SHA-256' }, key, 256));
  return `pbkdf2:210000:${b64(s)}:${b64(bits)}`;
}
async function verifyPassword(password: string, stored: string) {
  const p = stored.split(':'); if (p.length !== 4 || p[0] !== 'pbkdf2') return false;
  const computed = await passwordHash(password, unb64(p[2]));
  return computed === stored;
}"""
new_hash = """const PASSWORD_HASH_ITERATIONS = 100000;
async function passwordHash(password: string, salt?: Uint8Array, iterations = PASSWORD_HASH_ITERATIONS) {
  if (!Number.isInteger(iterations) || iterations < 1 || iterations > PASSWORD_HASH_ITERATIONS) {
    throw new Error(`Unsupported PBKDF2 iteration count (${iterations}).`);
  }
  const s = salt || crypto.getRandomValues(new Uint8Array(16));
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveBits']);
  const bits = new Uint8Array(await crypto.subtle.deriveBits({ name: 'PBKDF2', salt: s, iterations, hash: 'SHA-256' }, key, 256));
  return `pbkdf2:${iterations}:${b64(s)}:${b64(bits)}`;
}
async function verifyPassword(password: string, stored: string) {
  const p = stored.split(':');
  if (p.length !== 4 || p[0] !== 'pbkdf2') return false;
  const iterations = Number(p[1]);
  if (!Number.isInteger(iterations) || iterations < 1 || iterations > PASSWORD_HASH_ITERATIONS) return false;
  const computed = await passwordHash(password, unb64(p[2]), iterations);
  const expected = unb64(p[3]);
  const actual = unb64(computed.split(':')[3]);
  if (expected.length !== actual.length) return false;
  let diff = 0;
  for (let i = 0; i < expected.length; i++) diff |= expected[i] ^ actual[i];
  return diff === 0;
}"""
if (!source.includes(old_hash)) throw new Error("PBKDF2 source differs from expected baseline; no production change made.");
source = source.replace(old_hash, new_hash);
worker.write_text(source, encoding="utf-8");

