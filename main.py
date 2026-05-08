from __future__ import annotations

from db import connect, initialize_database
from ui import StockTrackerApp


def main() -> None:
    connection = connect()
    initialize_database(connection)
    app = StockTrackerApp(connection)
    app.mainloop()
    connection.close()


if __name__ == "__main__":
    main()
