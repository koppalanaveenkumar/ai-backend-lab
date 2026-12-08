import tiktoken

enc = tiktoken.get_encoding("o200k_base")
SYSTEM = "You are a helpful assistant."
QUESTION = "Can you explain how Docker containers work in simple terms?"
REPLY = "Docker packages an application with everything it needs to run. " * 4

def simulate(keep_last=None):
    history, total = [SYSTEM], 0
    for turn in range(1, 21):
        history.append(QUESTION)
        msgs = history if keep_last is None else [SYSTEM] + history[1:][-keep_last:]
        sent = sum(len(enc.encode(m)) for m in msgs)   # what THIS call sends
        total += sent
        history.append(REPLY)
        if turn in (1, 5, 10, 20):
            print(f"  turn {turn:2}: this call sends {sent:5} tokens | total so far {total:6}")
    return total

print("No trimming:")
a = simulate()
print("Keep only the last 6 messages:")
b = simulate(keep_last=6)
print(f"\nTrimming saved {100 * (a - b) / a:.0f}% of input tokens")