from dotenv import load_dotenv

from gfmemory.pipeline import MemoryGirlfriend

def main():
    load_dotenv()

    gf = MemoryGirlfriend()
    gf.start_session()
    print(gf)

    print("\nType 'exit' to end the session.\n")
    while True:
        user_msg = input("You: ").strip()
        if user_msg.lower() in {"exit", "quit"}:
            break
        if not user_msg:
            continue
        reply = gf.chat(user_msg)
        print(f"\nGF: {reply}\n")

    print("\nGenerating session summary...")
    summary = gf.end_session()
    if summary:
        print(f"  Learned: {summary.learned}")
        print(f"  Completed: {summary.completed}")

    gf.dashboard()


if __name__ == "__main__":
    main()
