"""Offline test: fake LLM and fake embeddings; no API key or network needed."""
import asyncio, tempfile
from types import SimpleNamespace as NS

from chromadb import EmbeddingFunction

from agent import calculate, run
from memory import Memory
from transcript import Transcript


class Embed(EmbeddingFunction):
    def __init__(self):
        pass

    def __call__(self, input):
        return [[float(len(t)), 1.0] for t in input]


def reply(content=None, calls=()):
    tc = [NS(id=str(i), function=NS(name=n, arguments=a)) for i, (n, a) in enumerate(calls)]
    msg = NS(content=content, tool_calls=tc, model_dump=lambda **_: {"role": "assistant"})
    return NS(choices=[NS(message=msg)])


class LLM:
    def __init__(self, *replies):
        it = iter(replies)
        async def create(**_):
            return next(it)
        self.chat = NS(completions=NS(create=create))


async def main():
    d = tempfile.mkdtemp()
    log, mem = Transcript(f"{d}/t.db"), Memory(f"{d}/m", "u", Embed())
    tools = NS(schemas=[])

    async def go(*replies):
        log.start("u", "p", "fake")
        return await run("p", "u", LLM(*replies), tools, mem, log)

    save = ("remember", '{"key":"holding:TCS.NS","fact":"Holds 5 TCS"}')
    assert await go(reply(calls=[save]), reply("saved")) == "saved"
    assert "Holds 5 TCS" in Memory(f"{d}/m", "u", Embed()).recall("x")  # persists
    assert Memory(f"{d}/m", "other", Embed()).recall("x") == "(none)"   # per user
    await go(reply(calls=[("forget", '{"key":"holding:TCS.NS"}')]), reply("sold"))
    assert mem.recall("x") == "(none)"

    assert calculate("(10 + 5) * 2") == ("30", False)
    assert calculate('{"expression":"10 / 2"}') == ("5.0", False)
    assert calculate("__import__('os').getcwd()")[1] is True

    calc = ("calculate", '{"expression":"(10 + 5) * 2"}')
    assert await go(reply(calls=[calc]), reply("30")) == "30"

    assert log.db.execute("SELECT count(*) FROM events WHERE role='tool'").fetchone()[0] == 3

    mem.call("remember", '{"key":"holding:infy","fact":"Holds 10 Infosys"}')
    mem.call("remember", '{"key":"holding:INFY ","fact":"Holds 12 Infosys"}')
    mine = mem.col.get(where={"user":"u"})
    assert len(mine["ids"]) == 1
    assert mine["documents"] == ["Holds 12 Infosys"]
    mem.call("forget", '{"key":" holding: infy "}')
    assert mem.col.get(where={"user":"u"})["ids"] == []

    print("all tests passed")


asyncio.run(main())
