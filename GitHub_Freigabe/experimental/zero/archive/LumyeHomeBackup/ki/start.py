import os

BASE = os.path.dirname(__file__)

def run(cmd):
    os.system(cmd)

while True:
    print("\n=== 🤖 KI CONTROL CENTER ===")
    print("1) TLS Visualizer")
    print("2) Qubit Visualizer")
    print("3) Demo Visualizer")
    print("4) Exit")

    choice = input("Select mission: ")

    if choice == "1":
        run(f"python {BASE}/visualizer/tls_visualizer1-1.py --h 0.5 --s 1 --v 1")

    elif choice == "2":
        run(f"python {BASE}/visualizer/tls_qubit_visualizer1.py")

    elif choice == "3":
        run(f"python {BASE}/experiments/demo_tls_qubit_visualizer.py")

    elif choice == "4":
        print("Shutdown. Stay legendary 😎")
        break

    else:
        print("Invalid choice – try again.")
