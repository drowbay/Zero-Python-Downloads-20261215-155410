import tkinter as tk

class DrawApp:
    def __init__(self, root):
        self.root = root
        self.root.title("📝 Lumÿè Popup Notes")
        self.root.geometry("600x400")
        self.root.attributes("-topmost", True)   # bleibt im Vordergrund

        self.canvas = tk.Canvas(root, bg="white")
        self.canvas.pack(fill="both", expand=True)

        self.last_x = None
        self.last_y = None
        self.brush_size = 3

        # Maus-Events
        self.canvas.bind("<Button-1>", self.start_draw)
        self.canvas.bind("<B1-Motion>", self.draw)

        # Shortcuts
        root.bind("c", self.clear_canvas)     # Taste C = löschen
        root.bind("+", self.brush_bigger)     # + = größer
        root.bind("-", self.brush_smaller)    # - = kleiner
        root.bind("<Escape>", lambda e: root.destroy())  # ESC = schließen

    def start_draw(self, event):
        self.last_x = event.x
        self.last_y = event.y

    def draw(self, event):
        x, y = event.x, event.y
        if self.last_x and self.last_y:
            self.canvas.create_line(
                self.last_x, self.last_y, x, y,
                width=self.brush_size,
                fill="black",
                capstyle=tk.ROUND,
                smooth=True
            )
        self.last_x = x
        self.last_y = y

    def clear_canvas(self, event=None):
        self.canvas.delete("all")

    def brush_bigger(self, event=None):
        self.brush_size += 1
        print("🖌️ Größe:", self.brush_size)

    def brush_smaller(self, event=None):
        if self.brush_size > 1:
            self.brush_size -= 1
        print("🖌️ Größe:", self.brush_size)


if __name__ == "__main__":
    root = tk.Tk()
    app = DrawApp(root)
    root.mainloop()
