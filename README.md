# Lobster Server Manager

Lobster Server Manager is a Windows desktop application for managing local Minecraft Java Edition servers through a graphical user interface. Built with Python and Tkinter, the application simplifies server administration by allowing users to start and stop servers, monitor console output, manage connected players, and edit server properties without manually interacting with a command-line terminal.

The project was designed with older Minecraft servers, including Beta 1.7.3, in mind. Support for other server versions depends on their Java requirements, console output format, and available commands.

<img width="993" height="822" alt="Screenshot 2026-11-29 213752" src="https://github.com/user-attachments/assets/1da0e638-64b4-4a25-b11f-f5f5ada6717f" />
<img width="993" height="822" alt="Screenshot 2026-11-29 213632" src="https://github.com/user-attachments/assets/a9d823b9-2b7a-4708-95e4-786c5aaa5e60" />

## Features

- **Server selection:** Select a local server directory and automatically locate a Java server JAR file.
- **Server controls:** Start and stop the selected Minecraft server from the graphical interface.
- **Live console:** View server logs and process output in real time.
- **Player tracking:** Detect player login and disconnection messages and display connected players.
- **Player management:** Double-click a player to access kick and player-to-player teleport commands.
- **Server properties editor:** View and modify existing properties through editable text fields while the server is stopped. Comments and other unedited lines are preserved when saving.
- **Graceful shutdown:** Send Minecraft's `stop` command and wait for the server to exit, including when closing the application window.
- **Multithreaded output handling:** Read server output on a background thread and transfer it through a thread-safe queue to the GUI.

## Requirements

- Windows
- Python 3 with Tkinter installed
- Java installed and accessible through the system `PATH` (use the Java version required by your Minecraft server)
- The `pywinpty` Python package
- An existing Minecraft Java Edition server directory containing a runnable server `.jar` file
- A server `.properties` file to use the properties editor

## Installation

1. Clone or download this repository.
2. Open PowerShell or a terminal in the application directory.
3. Install the required third-party Python package:

   ```powershell
   py -m pip install pywinpty
   py -m pip install -r requirements.txt
   ```

4. Verify that Java is installed:

   ```powershell
   java -version
   ```

5. Ensure that `main.py` and `LobsterIcon.ico` are located in the same directory.
6. Launch the application:

   ```powershell
   py main.py
   ```

Tkinter and the other imported Python modules are part of the Python standard library in a typical Windows Python installation. No additional Python packages are required by the current source code.

If you are using a packaged executable instead of the Python source, the steps for installing Python dependencies may not apply. Java and the Minecraft server files are still required.

## Usage

### Starting a server

1. Open Lobster Server Manager.
2. Click **Select server** and choose the folder containing your Minecraft server JAR and associated files.
3. Click **Run server**.
4. Monitor the server's startup progress in the **Server console**.

The application launches the selected JAR with Java using the equivalent of:

```powershell
java -Xmx1G -jar <server.jar> nogui
```

The server runs with its selected directory as its working directory. The current maximum Java heap allocation is 1 GB.

### Managing players

Connected players appear in the player list when their login messages are detected. Double-click a player's name to open the player options menu.

| Command | Description |
| --- | --- |
| Kick | Disconnects the selected player from the server. |
| Teleport | Moves the selected player to another player chosen from the active player list. |

### Editing server properties

1. Select a server directory while the server is stopped.
2. Click **Properties**.
3. Modify the desired property values.
4. Click **Save Changes** to write the changes to the selected properties file.
5. Start the server to apply the new configuration.

The editor modifies the file directly. Back up important configuration files before making changes.

### Stopping a server

Click **Stop server** to request a normal Minecraft shutdown. The application waits for the Java process to exit before re-enabling the server controls. Closing the application window also requests a normal shutdown if the server is running.

## Technologies

| Technology | Purpose |
| --- | --- |
| Python | Application logic and server administration |
| Tkinter | Desktop graphical user interface |
| Java | Minecraft server runtime |
| pywinpty | Windows pseudoterminal and communication with the Java process |
| threading | Background server-output collection |
| queue | Thread-safe communication between the background thread and GUI |
| pathlib / os | File and directory management |
| re | Matching player disconnection messages |

## Application Architecture

The application uses a Windows pseudoterminal to launch the Minecraft server and communicate with its console. A background thread reads server output and places it into a thread-safe queue. Tkinter periodically processes the queue on its main event-loop thread to update the console and player list without blocking the interface while waiting for server output.

```mermaid
flowchart LR
    GUI[Tkinter GUI] -->|Start, stop, player commands| PTY[Windows pseudoterminal]
    PTY <-->|Console input and output| JAVA[Minecraft Java server]
    PTY --> READER[Background reader thread]
    READER --> QUEUE[Thread-safe output queue]
    QUEUE -->|Periodic GUI updates| GUI
    GUI <-->|Read and save properties| FILE[Server properties file]
```

## Project Structure

The source application expects the following files:

```text
Lobster-Server-Manager/
├── main.py          # Application logic and graphical interface
├── LobsterIcon.ico  # Application window icon
└── README.md        # Project documentation
```

Minecraft server files are stored separately in the server directory selected by the user.

## Current Limitations

- The application currently targets Windows because it relies on `pywinpty`.
- If multiple JAR files exist in the selected folder, the application uses the last matching file encountered rather than prompting the user to choose one. Use a directory with only the intended server JAR.
- If multiple matching `.properties` files exist, the editor uses the last one encountered. Ensure that the intended configuration file is the only match.
- Player tracking depends on specific server console message formats and may not work reliably across all Minecraft versions or server implementations.
- The Java maximum heap allocation is currently fixed at 1 GB.
- The console is currently intended for viewing server output; arbitrary console command input is not implemented.
- The application assumes that the server is already configured. It does not download server software or configure networking and port forwarding.

## Potential Future Improvements

- Add a dedicated JAR selection dialog for folders containing multiple JAR files.
- Add support for additional Minecraft versions and server implementations.
- Improve player-event parsing and handling of different server log formats.
- Add configurable Java memory allocation and launch arguments.
- Add a manual console command input field and additional player administration commands.
- Improve the properties editor with validation, scrolling, and explicit selection of `server.properties`.
- Improve error handling for missing server files and unexpected server exits.

## Disclaimer

Lobster Server Manager is an independent project and is not affiliated with or endorsed by Mojang or Microsoft. Minecraft server software is not included in the application source. Users are responsible for obtaining and configuring their own server software and complying with its applicable terms.

[![Download Latest Release](https://img.shields.io/github/v/release/AlexTremblayDev/Lobster-Server-Starter?label=Download&style=for-the-badge&color=blue)](../../releases/latest)
