"""Long-term memory on Chroma: one record per fact, addressed by a stable key."""
import json
import chromadb


def _tool(name, desc, props):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in props.items()},
        "required": list(props)}}}


KEY = "Stable id, e.g. holding:INFY or holding:TCS.NS or pref:currency; no exchange text in holding keys"
MEMORY_TOOLS = [
    _tool("remember", "Save or overwrite a lasting fact about the user.",
          {"key": KEY, "fact": "Full sentence, e.g. 'Holds 10 shares of Infosys on NYSE (INFY)'"}),
    _tool("forget", "Delete a fact that is no longer true.", {"key": KEY}),
]


def normalize_key(key):
    key = key.strip()
    if ":" in key:
        kind, symbol = key.split(":", 1)
        if kind.lower() == "holding":
            return f"holding:{''.join(symbol.split()).upper()}"
    return key


class Memory:
    def __init__(self, path, user, embedding_function=None):
        extra = {"embedding_function": embedding_function} if embedding_function else {}
        client = chromadb.PersistentClient(path=path)
        self.col = client.get_or_create_collection("facts", **extra)
        self.user = user

    def recall(self, query, limit=50):
        """All facts while there are few (a portfolio needs every holding); else the closest ones."""
        mine = {"user": self.user}
        got = self.col.get(where=mine)
        ids, docs = got["ids"], got["documents"]
        if len(ids) > limit:
            got = self.col.query(query_texts=[query], n_results=limit, where=mine)
            ids, docs = got["ids"][0], got["documents"][0]
        return "\n".join(f"- [{i.split('|', 1)[1]}] {d}" for i, d in zip(ids, docs)) or "(none)"

    def call(self, name, args):
        try:
            a = json.loads(args)
            key = normalize_key(a["key"])
            rid = f"{self.user}|{key}"
            if name == "remember":
                self.col.upsert(ids=[rid], documents=[a["fact"]], metadatas=[{"user": self.user}])
                return f"Saved {key}", False
            if not self.col.get(ids=[rid])["ids"]:
                return f"No fact with key {key}", True
            self.col.delete(ids=[rid])
            return f"Forgot {key}", False
        except Exception as e:
            return f"Memory error: {e!r}", True
