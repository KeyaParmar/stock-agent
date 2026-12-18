"""Command-line agent: LLM + MCP tools + SQLite transcripts + Chroma memory."""
import argparse, ast, asyncio, json, operator, sys
from datetime import date

import openai
from openai import AsyncOpenAI

import config
from mcp_tools import MCPTools
from memory import MEMORY_TOOLS, Memory
from transcript import Transcript

CALCULATE_TOOLS = [{"type": "function", "function": {
    "name": "calculate", "description": "Evaluate arithmetic with +, -, *, / and brackets.",
    "parameters": {"type": "object", "properties": {"expression": {
        "type": "string", "description": "Arithmetic expression"}}, "required": ["expression"]}}}]


def calculate(expression):
    try:
        if isinstance(expression, str):
            try:
                parsed = json.loads(expression)
                if isinstance(parsed, dict) and "expression" in parsed:
                    expression = parsed["expression"]
            except json.JSONDecodeError:
                pass
        elif isinstance(expression, dict):
            expression = expression["expression"]

        ops = {ast.Add: operator.add, ast.Sub: operator.sub,
               ast.Mult: operator.mul, ast.Div: operator.truediv}

        def value(node):
            if isinstance(node, ast.Expression):
                return value(node.body)
            if isinstance(node, ast.Constant) and type(node.value) in (int, float):
                return node.value
            if isinstance(node, ast.BinOp) and type(node.op) in ops:
                return ops[type(node.op)](value(node.left), value(node.right))
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
                n = value(node.operand)
                return n if isinstance(node.op, ast.UAdd) else -n
            raise ValueError("only numbers, +, -, *, / and brackets are allowed")

        return str(value(ast.parse(expression, mode="eval"))), False
    except Exception as e:
        return f"Calculation error: {e}", True


SYSTEM = """You are a financial assistant. Today is {today}.
Rules:
- Never state a price or exchange rate from your own knowledge; call a tool.
- All arithmetic must use calculate.
- Yahoo symbols: NSE shares end in .NS (TCS.NS), BSE in .BO; US listings have no suffix (INFY is Infosys on NYSE).
  PB Fintech (Policybazaar) is POLICYBZR.NS. USD to INR rate is the symbol INR=X.
- If a price cannot be fetched, say so. Never guess.
- When the user states a lasting fact (holdings, preferences) call remember. When it stops being true,
  call forget, or remember again with the same key to overwrite it.
- A holding key must be exactly "holding:<Yahoo symbol>", for example holding:INFY or holding:TCS.NS;
  do not include exchange text in the key.
- State the currency, and show the arithmetic for conversions and totals.
Known facts about this user:
{facts}"""


async def run(prompt, user, llm, tools, memory, log, max_steps=10):
    facts = memory.recall(prompt)
    messages = [
        {"role": "system", "content": SYSTEM.format(today=date.today(), facts=facts)},
        {"role": "user", "content": prompt},
    ]
    log.add("system", content=messages[0]["content"])
    log.add("user", content=prompt)
    schemas = tools.schemas + MEMORY_TOOLS + CALCULATE_TOOLS

    for _ in range(max_steps):
        reply = await llm.chat.completions.create(model=config.MODEL, messages=messages, tools=schemas)
        msg = reply.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))
        log.add("assistant", content=msg.content, raw=messages[-1])
        if not msg.tool_calls:
            return msg.content or "(the model returned no text)"

        for call in msg.tool_calls:
            name, args = call.function.name, call.function.arguments
            if name == "calculate":
                result, is_error = calculate(args)
            else:
                result, is_error = (memory.call(name, args) if name in ("remember", "forget")
                                    else await tools.call(name, args))
            log.add("tool", content=result, tool=name, args=args, is_error=is_error)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    return f"Stopped after {max_steps} steps without a final answer."


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-p", "--prompt", required=True)
    ap.add_argument("-u", "--user", default="default", help="memory is kept per user")
    ap.add_argument("--mcp-config", default=".mcp.json")
    a = ap.parse_args()
    if not config.API_KEY:
        sys.exit("Set LLM_API_KEY (see README).")

    log = Transcript(config.DB_PATH)
    log.start(a.user, a.prompt, config.MODEL)
    try:
        async with MCPTools(a.mcp_config) as tools:
            llm = AsyncOpenAI(api_key=config.API_KEY, base_url=config.BASE_URL, max_retries=4)
            answer = await run(a.prompt, a.user, llm, tools, Memory(config.MEMORY_DIR, a.user), log)
        log.finish(answer, "ok")
        print(answer)
    except openai.APIError as e:
        log.finish(repr(e), "error")
        sys.exit("LLM API error.")
    except BaseException as e:
        log.finish(repr(e), "error")
        raise


if __name__ == "__main__":
    asyncio.run(main())
