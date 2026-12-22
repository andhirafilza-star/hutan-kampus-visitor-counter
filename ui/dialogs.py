"""Dialog Hapus Data (halaman Riwayat)."""
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton,
                               QRadioButton, QVBoxLayout)


def _short(text, n=42):
    text = text or ""
    return text if len(text) <= n else "…" + text[-(n - 1):]


class DeleteDataDialog(QDialog):
    """Pilih cara menghapus: per sesi (satu kali proses video) atau per rentang tanggal."""

    def __init__(self, db, d_from, d_to, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Hapus Data")
        self.setMinimumWidth(600)
        self.d_from, self.d_to = d_from, d_to
        self._session_ids = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(12)
        t = QLabel("Hapus data riwayat")
        t.setObjectName("h3")
        warn = QLabel("Data yang dihapus tidak bisa dikembalikan. "
                      "Ekspor dulu bila masih diperlukan.")
        warn.setObjectName("muted")
        warn.setWordWrap(True)
        lay.addWidget(t)
        lay.addWidget(warn)

        self.rb_session = QRadioButton("Per sesi (satu kali proses video)")
        self.cmb = QComboBox()
        sessions = db.list_sessions(d_from, d_to)
        for sid, start, tipe, sumber, n in sessions:
            self._session_ids.append(sid)
            self.cmb.addItem(f"#{sid}   {start}   |   {tipe}: {_short(sumber)}   |   {n} data")
        lay.addWidget(self.rb_session)
        lay.addWidget(self.cmb)

        n_range = db.count_range(d_from, d_to)
        self.rb_range = QRadioButton(f"Semua data pada rentang tanggal {d_from} s/d {d_to}")
        self.lbl_range = QLabel(f"{n_range} data akan dihapus.")
        self.lbl_range.setObjectName("muted")
        lay.addWidget(self.rb_range)
        lay.addWidget(self.lbl_range)

        self.rb_session.toggled.connect(self._sync)
        if self._session_ids:
            self.rb_session.setChecked(True)
        else:
            self.rb_session.setEnabled(False)
            self.rb_range.setChecked(True)
        self._sync()

        row = QHBoxLayout()
        row.addStretch()
        b_cancel = QPushButton("Batal")
        self.b_delete = QPushButton("Hapus")
        self.b_delete.setObjectName("danger")
        b_cancel.clicked.connect(self.reject)
        self.b_delete.clicked.connect(self.accept)
        row.addWidget(b_cancel)
        row.addWidget(self.b_delete)
        lay.addSpacing(6)
        lay.addLayout(row)

    def _sync(self, *_):
        self.cmb.setEnabled(self.rb_session.isChecked())

    def choice(self):
        """('session', id) atau ('range', (d_from, d_to))"""
        if self.rb_session.isChecked() and self._session_ids:
            return "session", self._session_ids[self.cmb.currentIndex()]
        return "range", (self.d_from, self.d_to)
