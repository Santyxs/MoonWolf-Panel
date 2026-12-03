#!/usr/bin/env python3
"""Restore cloud.rs + dashboard.ts from good commit and apply WebRTC patches."""
from pathlib import Path
import subprocess
import sys

GOOD = "e0db4d711e29014774cef9235c0c71fcdb8bf6ca"

def git_show(path: str) -> str:
    return subprocess.check_output(["git", "show", f"{GOOD}:{path}"], text=True)

def patch_cloud(t: str) -> str:
    old_allowed = '''fn direct_route_allowed(method: &str, path: &str) -> bool {
    if path.contains("://") || path.starts_with("//") || !path.starts_with("/api/") {
        return false;
    }
    let route = path.split('?').next().unwrap_or(path);
    [
        ("GET", "/api/files"),
        ("GET", "/api/files/content"),
        ("POST", "/api/files/content"),
        ("GET", "/api/files/download"),
        ("POST", "/api/files/upload-chunk"),
        ("GET", "/api/backups/download/:name"),
    ]
    .iter()
    .any(|(allowed_method, pattern)| {
        *allowed_method == method && direct_route_matches(route, pattern)
    })
}'''
    new_allowed = '''fn direct_route_allowed(method: &str, path: &str) -> bool {
    // Todas las rutas /api/* del agent local pueden ir por WebRTC.
    if path.contains("://") || path.starts_with("//") || !path.starts_with("/api/") {
        return false;
    }
    matches!(method, "GET" | "POST" | "DELETE" | "PATCH")
}'''
    if old_allowed not in t:
        raise SystemExit("cloud allowed block not found")
    t = t.replace(old_allowed, new_allowed)
    old_method = '''    let mut builder = match request.head.method.as_str() {
        "POST" => client.post(&url),
        "GET" => client.get(&url),
        _ => anyhow::bail!("Método no permitido para el canal directo"),
    }
    .header("Authorization", format!("Bearer {token}"))
    .header("X-MoonWolf-Token", &token)
    .timeout(Duration::from_secs(120));

    if request.head.method == "POST" {
        builder = builder
            .header(reqwest::header::CONTENT_TYPE, &request.head.content_type)
            .body(request.body);
    }'''
    new_method = '''    let mut builder = match request.head.method.as_str() {
        "GET" => client.get(&url),
        "POST" => client.post(&url),
        "DELETE" => client.delete(&url),
        "PATCH" => client.patch(&url),
        _ => anyhow::bail!("Método no permitido para el canal directo"),
    }
    .header("Authorization", format!("Bearer {token}"))
    .header("X-MoonWolf-Token", &token)
    .timeout(Duration::from_secs(120));

    if matches!(request.head.method.as_str(), "POST" | "PATCH" | "DELETE") && !request.body.is_empty() {
        builder = builder
            .header(reqwest::header::CONTENT_TYPE, &request.head.content_type)
            .body(request.body);
    }'''
    if old_method not in t:
        raise SystemExit("cloud method block not found")
    return t.replace(old_method, new_method)

def patch_dash(t: str) -> str:
    old = '''function isDirectRoute(method: string, pathname: string): boolean {
  const route = String(pathname || '').split('?')[0] ?? '';
  return DIRECT_ROUTES.some(routeEntry =>
    routeEntry[0] === method && pathMatchesPattern(route, routeEntry[1] ?? '')
  );
}'''
    new = '''function isDirectRoute(method: string, pathname: string): boolean {
  const route = String(pathname || '').split('?')[0] ?? '';
  // Todo /api/* del agent va por WebRTC cuando el canal está listo.
  // share-tokens vive en Cloud (Postgres), no en el agent.
  if (!route.startsWith('/api/')) return false;
  if (route.startsWith('/api/share-tokens')) return false;
  return method === 'GET' || method === 'POST' || method === 'DELETE' || method === 'PATCH';
}'''
    if old not in t:
        raise SystemExit("isDirectRoute not found")
    t = t.replace(old, new)
    old_on = '''  dc.onopen = () => {
    clearTimeout(direct.openTimer);
    direct.ready = true;
    direct.failures = 0;
    wakeDirect();
    addActivity('Canal directo con el Agent activo', 'ok', '⚡');
    updateAgentStatusBadges();
  };'''
    new_on = '''  dc.onopen = () => {
    clearTimeout(direct.openTimer);
    direct.ready = true;
    direct.failures = 0;
    wakeDirect();
    addActivity('Canal directo con el Agent activo', 'ok', '⚡');
    updateAgentStatusBadges();
    // Precarga las secciones lentas por WebRTC para que abran en <2s
    void warmDirectCaches();
  };'''
    if old_on not in t:
        raise SystemExit("onopen not found")
    t = t.replace(old_on, new_on)
    insert_after = '''function hasResultBody(result: RpcResult | null | undefined): boolean {
  return result?.bodyBytes !== undefined || result?.bodyBase64 !== undefined;
}
'''
    warm = '''
async function warmDirectCaches(): Promise<void> {
  if (!directReady()) return;
  const keys: Array<[string, string]> = [
    ['ports', '/api/ports'],
    ['startup', '/api/startup'],
    ['backups', '/api/backups'],
    ['databases:status', '/api/databases/status'],
    ['databases', '/api/databases'],
    ['versions:software', '/api/versions/software'],
  ];
  await Promise.allSettled(
    keys.map(([cacheKey, path]) =>
      cachedApi(cacheKey, path, undefined, VIEW_CACHE_TTL_MS, false).catch(() => null)
    )
  );
}

'''
    if insert_after not in t:
        raise SystemExit("hasResultBody not found")
    if "async function warmDirectCaches" not in t:
        t = t.replace(insert_after, insert_after + "\n" + warm)
    return t

def main() -> None:
    cloud = patch_cloud(git_show("agent/src/cloud.rs"))
    Path("agent/src/cloud.rs").write_text(cloud)
    print("wrote agent/src/cloud.rs", len(cloud))
    dash = patch_dash(git_show("dashboard.ts"))
    Path("dashboard.ts").write_text(dash)
    print("wrote dashboard.ts", len(dash))

if __name__ == "__main__":
    main()
