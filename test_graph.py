from langchain_core.messages import HumanMessage
from core.graph import app


if __name__ == "__main__":
    question = "مجموع فروش تکمیل شده هر شهر در ماه گذشته را بگو."

    initial_state = {
        "messages": [
            HumanMessage(content=question)
        ]
    }

    print(f"\n👤 سوال مدیر: {question}")
    print("-" * 60)

    for event in app.stream(initial_state, {"recursion_limit": 20}):
        for node_name, node_output in event.items():
            print(f"\n🔹 Node: {node_name}")

            if "next" in node_output:
                print(f"➡️ تصمیم بعدی: {node_output['next']}")

            if "messages" in node_output:
                last_msg = node_output["messages"][-1]

                print(f"📩 نوع پیام: {getattr(last_msg, 'type', 'unknown')}")
                print(f"👤 نام فرستنده: {getattr(last_msg, 'name', 'unknown')}")

                if getattr(last_msg, "tool_calls", None):
                    print("🛠️ Tool Call:")
                    print(last_msg.tool_calls)

                if getattr(last_msg, "content", None):
                    content = last_msg.content
                    print("📝 محتوا:")
                    print(content[:1000])
                    if len(content) > 1000:
                        print("... [ادامه محتوا حذف شد]")

            print("-" * 60)