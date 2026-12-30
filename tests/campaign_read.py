"""Confirm the Android app's public role has read access before the offline upgrade."""
import json,urllib.request
req=urllib.request.Request("https://fzrwwoxmerbikopwitcf.supabase.co/rest/v1/podium_founders_27?id=eq.1&select=enabled,preview,starts_ms,ends_ms,hint,hint_seconds,message,accent,dust,reveal_ms,badge,pressing,celebration,instagram_app_id",headers={"apikey":"sb_publishable_D-KH0fDAYpEgSBF4dgLXdQ_UW0aHSeq"})
with urllib.request.urlopen(req,timeout=20) as f:
    rows=json.load(f)
assert len(rows)==1
c=rows[0]
p=c["celebration"]
assert c['enabled'] and c['preview'] and p['preview_home']
assert p['playlist_id']=='PLU0I09Udd19A' and p['playlist_enabled']
assert not ({'tracks','playlist_title'} & p.keys())
print('CHECK live Founder Edition playlist metadata and no local song list',c['starts_ms'],c['ends_ms'],flush=True)
