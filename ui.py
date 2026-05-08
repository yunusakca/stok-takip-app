from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import services


MOVEMENT_LABELS = {"IN": "Giris", "OUT": "Cikis"}
LABEL_TO_MOVEMENT = {value: key for key, value in MOVEMENT_LABELS.items()}
UNIT_OPTIONS = ("adet", "kutu", "paket", "kg", "gram", "litre", "metre")


class StockTrackerApp(tk.Tk):
    def __init__(self, connection):
        super().__init__()
        self.connection = connection
        self.title("Stok Takip")
        self.geometry("1140x700")
        self.minsize(980, 620)

        self.products_by_tree_id: dict[str, int] = {}
        self.history_products_by_tree_id: dict[str, int] = {}
        self.stock_products_by_label: dict[str, int] = {}
        self.editing_product_id: int | None = None

        self._configure_style()
        self._build_layout()
        self.refresh_all()

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", rowheight=26)
        style.configure("TButton", padding=(10, 5))
        style.configure("TLabel", padding=(0, 2))

    def _build_layout(self) -> None:
        notebook = ttk.Notebook(self)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.products_tab = ttk.Frame(notebook, padding=10)
        self.stock_tab = ttk.Frame(notebook, padding=10)
        self.recent_tab = ttk.Frame(notebook, padding=10)
        self.history_tab = ttk.Frame(notebook, padding=10)

        notebook.add(self.products_tab, text="Urunler")
        notebook.add(self.stock_tab, text="Stok Islemi")
        notebook.add(self.recent_tab, text="Son Hareketler")
        notebook.add(self.history_tab, text="Urun Gecmisi")

        self._build_products_tab()
        self._build_stock_tab()
        self._build_recent_tab()
        self._build_history_tab()

    def _build_products_tab(self) -> None:
        form = ttk.LabelFrame(self.products_tab, text="Urun", padding=10)
        form.pack(fill=tk.X)

        ttk.Label(form, text="Kod").grid(row=0, column=0, sticky=tk.W)
        self.product_code_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.product_code_var, width=24).grid(
            row=1, column=0, sticky=tk.EW, padx=(0, 10)
        )

        ttk.Label(form, text="Ad").grid(row=0, column=1, sticky=tk.W)
        self.product_name_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.product_name_var).grid(
            row=1, column=1, sticky=tk.EW, padx=(0, 10)
        )

        ttk.Label(form, text="Birim").grid(row=0, column=2, sticky=tk.W)
        self.product_unit_var = tk.StringVar(value=UNIT_OPTIONS[0])
        ttk.Combobox(
            form,
            textvariable=self.product_unit_var,
            values=UNIT_OPTIONS,
            state="readonly",
            width=14,
        ).grid(row=1, column=2, sticky=tk.EW, padx=(0, 10))

        ttk.Label(form, text="Kritik Stok").grid(row=0, column=3, sticky=tk.W)
        self.product_critical_stock_var = tk.StringVar(value="0")
        ttk.Entry(form, textvariable=self.product_critical_stock_var, width=12).grid(
            row=1, column=3, sticky=tk.EW, padx=(0, 10)
        )

        ttk.Label(form, text="Urun Bilgisi").grid(row=2, column=0, sticky=tk.W, pady=(8, 0))
        self.product_description_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.product_description_var).grid(
            row=3, column=0, columnspan=3, sticky=tk.EW, padx=(0, 10)
        )

        self.save_product_button = ttk.Button(
            form, text="Kaydet", command=self.save_product
        )
        self.save_product_button.grid(row=3, column=3, sticky=tk.EW, padx=(0, 6))

        ttk.Button(form, text="Temizle", command=self.clear_product_form).grid(
            row=3, column=4, sticky=tk.EW
        )
        form.columnconfigure(1, weight=1)
        form.columnconfigure(2, weight=1)

        search_frame = ttk.Frame(self.products_tab)
        search_frame.pack(fill=tk.X, pady=(12, 6))
        ttk.Label(search_frame, text="Ara").pack(side=tk.LEFT)
        self.product_search_var = tk.StringVar()
        self.product_search_var.trace_add("write", lambda *_: self.refresh_products())
        ttk.Entry(search_frame, textvariable=self.product_search_var, width=36).pack(
            side=tk.LEFT, padx=(8, 0)
        )
        ttk.Button(search_frame, text="?", width=3, command=self.show_excel_info).pack(
            side=tk.RIGHT, padx=(6, 0)
        )
        ttk.Button(
            search_frame, text="Excel ile Urun Yukle", command=self.import_products_excel
        ).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(search_frame, text="Duzenle", command=self.load_selected_product).pack(
            side=tk.RIGHT
        )

        self.products_tree = self._create_tree(
            self.products_tab,
            columns=("code", "name", "unit", "stock", "critical", "description", "updated"),
            headings={
                "code": "Kod",
                "name": "Ad",
                "unit": "Birim",
                "stock": "Stok",
                "critical": "Kritik Stok",
                "description": "Urun Bilgisi",
                "updated": "Guncelleme",
            },
            widths={
                "code": 120,
                "name": 240,
                "unit": 80,
                "stock": 70,
                "critical": 90,
                "description": 260,
                "updated": 150,
            },
        )
        self.products_tree.bind("<<TreeviewSelect>>", self._on_product_selected)

    def _build_stock_tab(self) -> None:
        panel = ttk.LabelFrame(self.stock_tab, text="Stok Giris / Cikis", padding=12)
        panel.pack(fill=tk.X)

        ttk.Label(panel, text="Urun").grid(row=0, column=0, sticky=tk.W)
        self.stock_product_var = tk.StringVar()
        self.stock_product_combo = ttk.Combobox(
            panel,
            textvariable=self.stock_product_var,
            state="readonly",
            width=34,
        )
        self.stock_product_combo.grid(
            row=1, column=0, sticky=tk.EW, padx=(0, 10)
        )

        ttk.Label(panel, text="Islem").grid(row=0, column=1, sticky=tk.W)
        self.movement_type_var = tk.StringVar(value="Giris")
        ttk.Combobox(
            panel,
            textvariable=self.movement_type_var,
            values=("Giris", "Cikis"),
            state="readonly",
            width=12,
        ).grid(row=1, column=1, sticky=tk.EW, padx=(0, 10))

        ttk.Label(panel, text="Miktar").grid(row=0, column=2, sticky=tk.W)
        self.quantity_var = tk.StringVar()
        ttk.Entry(panel, textvariable=self.quantity_var, width=12).grid(
            row=1, column=2, sticky=tk.EW, padx=(0, 10)
        )

        ttk.Label(panel, text="Not").grid(row=0, column=3, sticky=tk.W)
        self.note_var = tk.StringVar()
        ttk.Entry(panel, textvariable=self.note_var).grid(
            row=1, column=3, sticky=tk.EW, padx=(0, 10)
        )

        ttk.Button(panel, text="Islemi Kaydet", command=self.save_stock_movement).grid(
            row=1, column=4, sticky=tk.E
        )
        panel.columnconfigure(3, weight=1)

        help_text = "Stok islemi icin urunu listeden secin."
        ttk.Label(self.stock_tab, text=help_text).pack(anchor=tk.W, pady=(10, 0))

    def _build_recent_tab(self) -> None:
        top = ttk.Frame(self.recent_tab)
        top.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(top, text="Yenile", command=self.refresh_recent_movements).pack(
            side=tk.RIGHT
        )
        self.recent_tree = self._create_movement_tree(self.recent_tab)

    def _build_history_tab(self) -> None:
        container = ttk.Frame(self.history_tab)
        container.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(container)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        right = ttk.Frame(container)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0))

        ttk.Label(left, text="Urunler").pack(anchor=tk.W)
        self.history_product_tree = self._create_tree(
            left,
            columns=("code", "name", "unit", "stock"),
            headings={"code": "Kod", "name": "Ad", "unit": "Birim", "stock": "Stok"},
            widths={"code": 110, "name": 220, "unit": 80, "stock": 70},
        )
        self.history_product_tree.bind("<<TreeviewSelect>>", self.refresh_product_history)

        ttk.Label(right, text="Hareket Gecmisi").pack(anchor=tk.W)
        self.history_tree = self._create_movement_tree(right)

    def _create_tree(
        self,
        parent: ttk.Frame,
        columns: tuple[str, ...],
        headings: dict[str, str],
        widths: dict[str, int],
    ) -> ttk.Treeview:
        frame = ttk.Frame(parent)
        frame.pack(fill=tk.BOTH, expand=True)

        tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        y_scroll = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=tree.yview)
        x_scroll = ttk.Scrollbar(frame, orient=tk.HORIZONTAL, command=tree.xview)
        tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        for column in columns:
            tree.heading(column, text=headings[column])
            tree.column(column, width=widths.get(column, 120), anchor=tk.W)

        tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        return tree

    def _create_movement_tree(self, parent: ttk.Frame) -> ttk.Treeview:
        return self._create_tree(
            parent,
            columns=(
                "created",
                "code",
                "name",
                "type",
                "quantity",
                "previous",
                "new",
                "note",
            ),
            headings={
                "created": "Tarih",
                "code": "Kod",
                "name": "Urun",
                "type": "Islem",
                "quantity": "Miktar",
                "previous": "Onceki",
                "new": "Sonraki",
                "note": "Not",
            },
            widths={
                "created": 150,
                "code": 110,
                "name": 220,
                "type": 80,
                "quantity": 80,
                "previous": 80,
                "new": 80,
                "note": 240,
            },
        )

    def save_product(self) -> None:
        try:
            if self.editing_product_id is None:
                product = services.create_product(
                    self.connection,
                    self.product_code_var.get(),
                    self.product_name_var.get(),
                    self.product_unit_var.get(),
                    self.product_critical_stock_var.get(),
                    self.product_description_var.get(),
                )
                success_message = "Urun kaydedildi."
            else:
                product = services.update_product(
                    self.connection,
                    self.editing_product_id,
                    self.product_code_var.get(),
                    self.product_name_var.get(),
                    self.product_unit_var.get(),
                    self.product_critical_stock_var.get(),
                    self.product_description_var.get(),
                )
                success_message = "Urun guncellendi."
        except services.StockTrackerError as exc:
            messagebox.showerror("Urun kaydedilemedi", str(exc))
            return

        self.clear_product_form()
        self.refresh_all()
        self.select_stock_product(product.id)
        messagebox.showinfo("Kaydedildi", success_message)

    def clear_product_form(self) -> None:
        self.editing_product_id = None
        self.product_code_var.set("")
        self.product_name_var.set("")
        self.product_unit_var.set(UNIT_OPTIONS[0])
        self.product_critical_stock_var.set("0")
        self.product_description_var.set("")
        self.save_product_button.configure(text="Kaydet")

    def load_selected_product(self) -> None:
        selected = self.products_tree.selection()
        if not selected:
            messagebox.showwarning("Urun secilmedi", "Duzenlemek icin bir urun secin.")
            return
        product_id = self.products_by_tree_id.get(selected[0])
        if product_id is None:
            return
        try:
            product = services.get_product_by_id(self.connection, product_id)
        except services.StockTrackerError as exc:
            messagebox.showerror("Urun acilamadi", str(exc))
            return

        self.editing_product_id = product.id
        self.product_code_var.set(product.code)
        self.product_name_var.set(product.name)
        self.product_unit_var.set(product.unit)
        self.product_critical_stock_var.set(str(product.critical_stock))
        self.product_description_var.set(product.description)
        self.save_product_button.configure(text="Guncelle")

    def import_products_excel(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Excel ile urun yukle",
            filetypes=(("Excel dosyalari", "*.xlsx"), ("Tum dosyalar", "*.*")),
        )
        if not file_path:
            return

        try:
            imported_count = services.import_products_from_excel(self.connection, file_path)
        except services.StockTrackerError as exc:
            messagebox.showerror("Excel yuklenemedi", str(exc))
            return

        self.clear_product_form()
        self.refresh_all()
        messagebox.showinfo("Excel yuklendi", f"{imported_count} urun ice aktarildi.")

    def show_excel_info(self) -> None:
        messagebox.showinfo(
            "Excel formati",
            "Excel dosyasinin ilk satiri su basliklardan olusmalidir:\n\n"
            "kod | Ad | birim | stok | kritik stok | ürün açıklaması\n\n"
            "Kod, Ad ve birim zorunludur. Bu alanlardan biri bos olan satir varsa "
            "yukleme yapilmaz. Stok ve kritik stok bos birakilirsa 0 kabul edilir.",
        )

    def save_stock_movement(self) -> None:
        try:
            product_id = self.stock_products_by_label.get(self.stock_product_var.get())
            if product_id is None:
                raise services.ValidationError("Lutfen bir urun secin.")
            product = services.get_product_by_id(self.connection, product_id)
            quantity = int(self.quantity_var.get().strip())
            movement_type = LABEL_TO_MOVEMENT[self.movement_type_var.get()]
            new_stock = (
                product.current_stock + quantity
                if movement_type == "IN"
                else product.current_stock - quantity
            )
            if (
                movement_type == "OUT"
                and new_stock >= 0
                and new_stock < product.critical_stock
                and not messagebox.askyesno(
                    "Kritik stok uyarisi",
                    "Bu islemden sonra urun kritik stok seviyesinin altina dusecek.\n\n"
                    f"Urun: {product.code} - {product.name}\n"
                    f"Mevcut stok: {product.current_stock} {product.unit}\n"
                    f"Kritik stok: {product.critical_stock} {product.unit}\n"
                    f"Islem sonrasi stok: {new_stock} {product.unit}\n\n"
                    "Isleme devam etmek istiyor musunuz?",
                )
            ):
                return
            services.adjust_stock(
                self.connection,
                product_id,
                movement_type,
                quantity,
                self.note_var.get(),
            )
        except ValueError:
            messagebox.showerror("Gecersiz miktar", "Miktar tam sayi olmalidir.")
            return
        except services.StockTrackerError as exc:
            messagebox.showerror("Islem kaydedilemedi", str(exc))
            return

        self.quantity_var.set("")
        self.note_var.set("")
        self.refresh_all()
        messagebox.showinfo("Kaydedildi", "Stok islemi kaydedildi.")

    def refresh_all(self) -> None:
        self.refresh_products()
        self.refresh_stock_products()
        self.refresh_history_products()
        self.refresh_recent_movements()
        self.refresh_product_history()

    def refresh_products(self) -> None:
        products = services.list_products(self.connection, self.product_search_var.get())
        self._clear_tree(self.products_tree)
        self.products_by_tree_id.clear()
        for product in products:
            item_id = self.products_tree.insert(
                "",
                tk.END,
                values=(
                    product.code,
                    product.name,
                    product.unit,
                    product.current_stock,
                    product.critical_stock,
                    product.description,
                    product.updated_at,
                ),
            )
            self.products_by_tree_id[item_id] = product.id

    def refresh_stock_products(self) -> None:
        current_product_id = self.stock_products_by_label.get(self.stock_product_var.get())
        products = services.list_products(self.connection)
        labels = [self._product_label(product) for product in products]
        self.stock_products_by_label = {
            self._product_label(product): product.id for product in products
        }
        self.stock_product_combo.configure(values=labels)

        if current_product_id is not None:
            self.select_stock_product(current_product_id)
        elif labels and self.stock_product_var.get() not in labels:
            self.stock_product_var.set(labels[0])
        elif not labels:
            self.stock_product_var.set("")

    def refresh_history_products(self) -> None:
        products = services.list_products(self.connection)
        self._clear_tree(self.history_product_tree)
        self.history_products_by_tree_id.clear()
        for product in products:
            item_id = self.history_product_tree.insert(
                "",
                tk.END,
                values=(product.code, product.name, product.unit, product.current_stock),
            )
            self.history_products_by_tree_id[item_id] = product.id

    def refresh_recent_movements(self) -> None:
        movements = services.list_recent_movements(self.connection)
        self._populate_movements(self.recent_tree, movements)

    def refresh_product_history(self, _event=None) -> None:
        selected = self.history_product_tree.selection()
        if not selected:
            self._clear_tree(self.history_tree)
            return
        product_id = self.history_products_by_tree_id.get(selected[0])
        if product_id is None:
            return
        movements = services.list_recent_movements(self.connection, product_id=product_id)
        self._populate_movements(self.history_tree, movements)

    def _populate_movements(self, tree: ttk.Treeview, movements) -> None:
        self._clear_tree(tree)
        for movement in movements:
            tree.insert(
                "",
                tk.END,
                values=(
                    movement.created_at,
                    movement.product_code,
                    movement.product_name,
                    MOVEMENT_LABELS[movement.movement_type],
                    movement.quantity,
                    movement.previous_stock,
                    movement.new_stock,
                    movement.note,
                ),
            )

    def _on_product_selected(self, _event=None) -> None:
        selected = self.products_tree.selection()
        if not selected:
            return
        values = self.products_tree.item(selected[0], "values")
        if values:
            product_id = self.products_by_tree_id.get(selected[0])
            if product_id is not None:
                self.select_stock_product(product_id)

    def select_stock_product(self, product_id: int) -> None:
        for label, label_product_id in self.stock_products_by_label.items():
            if label_product_id == product_id:
                self.stock_product_var.set(label)
                return

    @staticmethod
    def _product_label(product) -> str:
        return f"{product.code} - {product.name} ({product.current_stock} {product.unit})"

    @staticmethod
    def _clear_tree(tree: ttk.Treeview) -> None:
        for item in tree.get_children():
            tree.delete(item)
