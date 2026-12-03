from pathlib import Path

# dashboard.ts
dash = Path("dashboard.ts")
text = dash.read_text(encoding="utf-8")
if "value['serverPort'] != null" in text:
    print("dashboard already fixed")
else:
    for a, b in [
        ("value['serverPort'] !== undefined", "value['serverPort'] != null"),
        ("value['versionDetection'] !== undefined", "value['versionDetection'] != null"),
        ("value['javaRuntime'] !== undefined", "value['javaRuntime'] != null"),
    ]:
        if a not in text:
            raise SystemExit(f"dashboard missing: {a}")
        text = text.replace(a, b, 1)
    dash.write_text(text, encoding="utf-8")
    print("dashboard fixed")

# agent local.rs
loc = Path("agent/src/local.rs")
text = loc.read_text(encoding="utf-8")
if "version_detection.is_null()" in text:
    print("local already fixed")
else:
    old = '''    Ok(json_ok(json!({
        "config": cfg,
        "jars": jars,
        "serverPort": server_port,
        "versionDetection": version_detection,
    })))'''
    new = '''    let mut payload = json!({
        "config": cfg,
        "jars": jars,
    });
    if let Some(port) = server_port {
        payload["serverPort"] = json!(port);
    }
    if !version_detection.is_null() {
        payload["versionDetection"] = version_detection;
    }
    Ok(json_ok(payload))'''
    if old not in text:
        raise SystemExit("local block not found")
    loc.write_text(text.replace(old, new, 1), encoding="utf-8")
    print("local fixed")

assert "value['serverPort'] != null" in dash.read_text(encoding="utf-8")
print("ok")
