from pathlib import Path

path = Path("agent/src/main.rs")
text = path.read_text(encoding="utf-8")
old = """    let tag = tag.to_owned();
    if tag.split('.').count() != 3
        || tag
            .split('.')
            .any(|part| part.is_empty() || !part.chars().all(|c| c.is_ascii_digit()))
    {
        anyhow::bail!("Release ignorado: versión de Agent no válida: {tag}");
    }"""
new = """    let tag = tag.to_owned();
    // Acepta agent-vX.Y y agent-vX.Y.Z (los releases públicos usan a menudo X.Y).
    let parts: Vec<&str> = tag.split('.').collect();
    if !(2..=3).contains(&parts.len())
        || parts
            .iter()
            .any(|part| part.is_empty() || !part.chars().all(|c| c.is_ascii_digit()))
    {
        anyhow::bail!("Release ignorado: versión de Agent no válida: {tag}");
    }"""
if "2..=3" in text:
    print("already fixed")
elif old not in text:
    raise SystemExit("version validation block not found")
else:
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print("fixed")
assert "2..=3" in path.read_text(encoding="utf-8")
