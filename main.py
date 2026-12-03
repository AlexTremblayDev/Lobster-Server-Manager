"""Manage a Minecraft server through a Tkinter desktop interface.

This Windows application starts a configured Java server in a pseudoconsole,
displays its output, tracks player connection messages, and requests graceful
shutdown when the server is stopped or the window is closed.

Server output is read on a background thread and passed to the Tkinter event
loop through a thread-safe queue. The server JAR filename is configured in
``runServer``.
"""

from importlib.resources import path
from pathlib import Path
import re
import tkinter as tk
from tkinter import filedialog
from tkinter import Listbox
import subprocess
import queue
import threading
from winpty import PtyProcess
import os

# TODO: Auto-detect server .JAR file for more universal use.
# TODO: Allow server properties changes in application.

activePlayerList = set()
consoleBuffer = ""
global propertiesList
propertiesList = []

def fileSelect():
    """Select a server directory and enable the Run button.

    Stores the chosen directory in the module-level ``path`` variable.
    The current folder-name extraction assumes a forward slash in the path.
    Cancelling the dialog leaves the controls unchanged.
    """
    global path, jarFile
    jarFile = None
    path = filedialog.askdirectory(title="Select a folder")
    if path:
        for name in os.listdir(path):
            full_path_jar = os.path.join(path, name)
            if os.path.isfile(full_path_jar):
                if name.lower().endswith(".jar"):
                    jarFile = full_path_jar
        for i in range(len(path)):
            currentCharacter = path[(i * -1)]
            if currentCharacter == "/":
                serverTitleLabel.config(text=f"{path[(i * -1) + 1:len(path)]}")
                runServerButton.config(state=tk.NORMAL)
                propertiesButton.config(state=tk.NORMAL)
                break
        # Retained legacy implementation; not executed.
        '''
        try:
            global serverProcess
            serverProcess = subprocess.Popen(["powershell", "-Command", "java -Xmx1G -jar poseidon-craftbukkit-1.1.12-261108-0541-6943873.jar nogui"], cwd=path, stdin=subprocess.PIPE, text=True)
            fileSelectButton.grid_forget()
        except Exception as e:
            consoleTextBox.insert(tk.END, f"Couldn't find .JAR file in the selected folder. {e.stderr}\n")
            fileSelectButton.grid()
        else:
            runServerButton.config(state=tk.NORMAL)
            stopServerButton.config(state=tk.NORMAL)
        '''

# Active pseudoconsole process, or None before the first launch.
serverProcess = None

# Cross-thread channel for console output; GUI widgets are updated on the main thread.
serverOutput = queue.Queue()


def readServerOutput():
    """Read server console output and enqueue it for the GUI.

    Intended to run in a daemon thread. Stops when the process exits,
    reaches end-of-file, or raises an error. Unexpected read errors are
    added to the output queue for display.
    """

    global serverProcess

    while serverProcess and serverProcess.isalive():
        try:
            output = serverProcess.read(4096)

            if output:
                serverOutput.put(output)

        except EOFError:
            break

        except Exception as e:
            serverOutput.put(f"\nConsole error: {e}\n")
            break



def detectPlayerEvent(line):
    """Detect player join and leave events across Minecraft versions."""

    # Remove ANSI terminal formatting.
    line = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", line)

    # Remove legacy and modern console prefixes.
    message = re.sub(
        r"^(?:(?:\d{4}-\d{2}-\d{2} )?\d{2}:\d{2}:\d{2}\s+|\[\d{2}:\d{2}:\d{2}\]\s*)?(?:\[(?:[^\]]*/)?INFO\]|\[\d{2}:\d{2}:\d{2} INFO\]):?\s*",
        "",
        line.strip()
    )

    joinPatterns = [
        r"^([A-Za-z0-9_]{1,16})\s*\[.*?\]:?\s+logged in with entity id\b",
        r"^([A-Za-z0-9_]{1,16}) joined the game\.?$"
    ]

    leavePatterns = [
        r"^([A-Za-z0-9_]{1,16}) lost connection:",
        r"^([A-Za-z0-9_]{1,16}) left the game\.?$"
    ]

    for pattern in joinPatterns:
        match = re.match(pattern, message)

        if match:
            return "join", match.group(1)

    for pattern in leavePatterns:
        match = re.match(pattern, message)

        if match:
            return "leave", match.group(1)

    return None, None


def refreshPlayerList():
    """Synchronize the GUI with the active player set."""

    playerListBox.delete(0, tk.END)

    for player in sorted(activePlayerList, key=str.lower):
        playerListBox.insert(tk.END, player)


def updateConsole():
    """Display server output and process player connection events."""

    global consoleBuffer

    playersChanged = False

    while not serverOutput.empty():
        output = serverOutput.get_nowait()

        consoleTextBox.insert(tk.END, output)
        consoleTextBox.see(tk.END)

        # Buffer incomplete console lines.
        consoleBuffer += output

        lines = consoleBuffer.split("\n")
        consoleBuffer = lines.pop()

        for line in lines:
            event, player = detectPlayerEvent(line)

            if event == "join":
                if player not in activePlayerList:
                    activePlayerList.add(player)
                    playersChanged = True

            elif event == "leave":
                if player in activePlayerList:
                    activePlayerList.discard(player)
                    playersChanged = True

    # Clear players if the server has stopped.
    if serverProcess is not None and not serverProcess.isalive():
        if activePlayerList:
            activePlayerList.clear()
            playersChanged = True

    if playersChanged:
        refreshPlayerList()

    homeWindow.after(100, updateConsole)



def runServer():
    """Launch the configured Minecraft server in a Windows pseudoconsole.

    Uses the selected directory as the process working directory, starts a
    daemon thread to collect console output, and updates button states.
    Does not start another server while the current process is alive.
    Launch errors are reported in the console widget.
    """

    global serverProcess, consoleBuffer

    try:
        if serverProcess and serverProcess.isalive():
            consoleTextBox.insert(
                tk.END, "Server is already running.\n"
            )
            return

        serverProcess = PtyProcess.spawn(
            ["java", "-Xmx1G", "-jar", str(jarFile), "nogui"],
            cwd=path
        )

        consoleBuffer = ""
        activePlayerList.clear()
        refreshPlayerList()

        threading.Thread(
            target=readServerOutput,
            daemon=True
        ).start()

        fileSelectButton.config(state=tk.DISABLED)
        runServerButton.config(state=tk.DISABLED)
        stopServerButton.config(state=tk.NORMAL)
        propertiesButton.config(state=tk.DISABLED)

        consoleTextBox.insert(
            tk.END, "Starting Minecraft server...\n"
        )

    except Exception as e:
        consoleTextBox.insert(
            tk.END, f"Error starting server: {e}\n"
        )


def stopServer():
    """Request a graceful shutdown of the running Minecraft server.

    Writes Minecraft's ``stop`` command to the pseudoconsole rather than
    terminating Java forcibly. Disables the Stop button and begins polling
    for process exit. Reports errors in the console widget.
    """

    global serverProcess

    try:
        if serverProcess is None or not serverProcess.isalive():
            consoleTextBox.insert(
                tk.END, "Server is not running.\n"
            )
            return

        serverProcess.write("stop\r")

        consoleTextBox.insert(
            tk.END,
            "Stop command sent. Waiting for world save...\n"
        )

        stopServerButton.config(state=tk.DISABLED)

        waitForServerStop()

    except Exception as e:
        consoleTextBox.insert(
            tk.END, f"Error stopping server: {e}\n"
        )


def waitForServerStop():
    """Poll for server exit and restore the controls when it stops.

    Uses ``after`` to recheck every 500 milliseconds without blocking
    the Tkinter event loop.
    """

    if serverProcess and serverProcess.isalive():
        homeWindow.after(500, waitForServerStop)

    else:
        consoleTextBox.insert(
            tk.END, "Minecraft server has shut down.\n"
        )
        activePlayerList.clear()
        fileSelectButton.config(state=tk.NORMAL)
        runServerButton.config(state=tk.NORMAL)
        stopServerButton.config(state=tk.DISABLED)
        propertiesButton.config(state=tk.NORMAL)
        playerListBox.delete(0, tk.END)


def onClose():
    """Handle window close without interrupting an active server shutdown.

    Requests a normal Minecraft shutdown if Java is still running and
    defers window destruction until the process exits.
    """
    if serverProcess is not None and serverProcess.isalive():

        serverProcess.write("stop\r")

        waitForClose()

    else:
        homeWindow.destroy()


def waitForClose():
    """Destroy the GUI after the server exits.

    While Java remains alive, schedule another check after 500 milliseconds
    rather than blocking Tkinter's event loop.
    """
    if serverProcess is not None and serverProcess.isalive():

        homeWindow.after(500, waitForClose)

    else:
        homeWindow.destroy()

def playerSelectedEvent(event):
    """Handles double click event from playerListBox.

    Calls ''openPlayerOptions()'' with players name from playerListBox as arg.
    """
    selected = playerListBox.curselection()

    if selected:
        playerName = playerListBox.get(selected[0])
        openPlayerOptions(playerName)

def openPlayerOptions(playerName):
    """Opens player options window for player playerName.
    
    Creates player options menu where user can select commands
    to execute with target playerName.
    """
    playerOptionsWindow = tk.Toplevel()
    playerOptionsWindow.title("Player Options")
    playerOptionsWindow.geometry("400x400")
    playerOptionsWindow.configure(background="cornsilk")

    command_list = (
        'Select command',
        'Kick',
        'Teleport'
    )
    command_selected = tk.StringVar(value=command_list[0])
    playerOptions = tk.OptionMenu(
        playerOptionsWindow,
        command_selected,
        *command_list,
        command=lambda selection: command(selection, playerName)
    )
    playerOptions.grid(column=0, row=0)

# TODO: Add more command options.
def command(command_selected, playerName):
    """Executes command selected in option menu.
    """

    # If user selected "kick", write kick command to server console and remove kicked player from active players
    if command_selected == "Kick":
        serverProcess.write(f"kick {playerName}\n")
    # If user selected "teleport", open active player list for target player to teleport to
    elif command_selected == "Teleport":
        teleportWindow = tk.Toplevel()
        teleportWindow.title("Teleport Player")
        teleportWindow.geometry("300x100")
        
        teleportWindow.configure(
            background="cornsilk"
        )

        teleportLabel = tk.Label(teleportWindow, text="Teleport " + playerName + " to ", bg="cornsilk")
        teleportLabel.grid(column=0, row=0)

        teleportSelection = tk.StringVar(value="Choose player")

        teleportOptions = tk.OptionMenu(
            teleportWindow,
            teleportSelection,
            "Choose player",
            *sorted(activePlayerList - {playerName}, key=str.lower),
            command=lambda selection: serverProcess.write(
                f"tp {playerName} {selection}\n"
            ) if selection != "Choose player" else None
        )

        teleportOptions.grid(column=1, row=0)

        # Beta 1.7.3 does not support teleport to coordinate, may be added in the future.
        ''' 
        xCoordText = tk.Text(
            teleportWindow,
            height=1,
            width=5
        )
        yCoordText = tk.Text(
            teleportWindow,
            height=1,
            width=5
        )
        zCoordText = tk.Text(
            teleportWindow,
            height=1,
            width=5
        )
        '''
        pass

# TODO: Finish allowing server properties changes in application.
'''Create server properties window.

Create labels and text fields pretaining to each property
in the properties file of the server directory.
'''
def openServerProperties():
    propertiesWindow = tk.Toplevel()
    propertiesWindow.title("Server Properties")
    propertiesWindow.geometry("400x500")
    propertiesWindow.configure(bg="cornsilk")

    # Locates .properties file in server directory.
    for name in os.listdir(path):
        full_path = os.path.join(path, name)
        if os.path.isfile(full_path):
            if ".properties" in full_path:
                filePath = full_path
    
    propertyFields = {}

    with open(filePath, "r") as propFile:
        lines = propFile.readlines()

    i = 0
    # Iterate over .properties file contents and create labels and text fields for each.
    for line in lines:
        if "=" in line and not line.lstrip().startswith(("#", "!")):
            propertyName, propertyValue = line.split("=", 1)

            propLabel = tk.Label(
                propertiesWindow,
                text=propertyName,
                bg="cornsilk",
                justify="right"
            )
            propLabel.grid(column=0, row=i, sticky=tk.E)

            propTextField = tk.Entry(
                propertiesWindow,
                width=20,
                bg="#FFFCEE",
                font="SegoeUI 9"
            )
            propTextField.insert(0, propertyValue.rstrip("\r\n"))
            propTextField.grid(column=1, row=i, padx=1)

            propertyFields[propertyName] = propTextField

            i += 1

    '''Handles save properties button.

    Iterates over properties in GUI and changes 
    properties file to match the GUI.
    '''
    def saveProperties():
        with open(filePath, "w") as propFile:
            for line in lines:
                if "=" in line and not line.lstrip().startswith(("#", "!")):
                    propertyName = line.split("=", 1)[0]

                    newValue = propertyFields[propertyName].get()

                    propFile.write(f"{propertyName}={newValue}\n")
                else:
                    propFile.write(line)

        propertiesWindow.destroy()

    saveButton = tk.Button(
        propertiesWindow,
        text="Save Changes",
        command=saveProperties
    )
    saveButton.grid(column=0, row=i, columnspan=2, pady=10)

homeWindow = tk.Tk()
homeWindow.title("Lobster Server Manager")
homeWindow.geometry("1000x800")
homeWindow.configure(bg="cornsilk")
iconPath = Path(__file__).resolve().parent / "LobsterIcon.ico"
homeWindow.iconbitmap(str(iconPath))

homeWindow.columnconfigure(0, weight=1)
homeWindow.rowconfigure(4, weight=5)

# Group server controls, console output, and connected-player information.
buttonFrame = tk.Frame(homeWindow, width=20, height=20, borderwidth=2, bg="cornsilk")
buttonFrame.grid(column=0, row=0, sticky=tk.NW)

consoleFrame = tk.Frame(homeWindow, width=20, height=20, borderwidth=2, bg="cornsilk2", relief=tk.RAISED)
consoleFrame.grid(column=0, row=4, sticky=tk.SW)

serverGUIFrame = tk.Frame(homeWindow, width=200, height=600, borderwidth=2, bg="cornsilk")
serverGUIFrame.grid(column=2, row=0, rowspan=4, sticky=tk.NSEW)

# Server selection and lifecycle controls.
serverTitleLabel = tk.Label(buttonFrame, text="no server selected", bg="cornsilk")
serverTitleLabel.pack()

fileSelectButton = tk.Button(buttonFrame, text="Select server", width=20, bg="cornsilk2", command=fileSelect)
fileSelectButton.pack()

runServerButton = tk.Button(buttonFrame, text="Run server", width=20, bg="cornsilk2", command=runServer)
runServerButton.config(state=tk.DISABLED)
runServerButton.pack()

stopServerButton = tk.Button(buttonFrame, text="Stop server", width=20, bg="cornsilk2", command=stopServer)
stopServerButton.config(state=tk.DISABLED)
stopServerButton.pack()

propertiesButton = tk.Button(buttonFrame, text="Properties", width=20, bg="cornsilk2", command=openServerProperties)
propertiesButton.config(state=tk.DISABLED)
propertiesButton.pack()

# Console messages are appended by updateConsole() on the GUI thread.
consoleLabel = tk.Label(consoleFrame, text="Server console", bg="cornsilk2", justify="left")
consoleLabel.grid(column=0, row=0, sticky=tk.W)

consoleTextBox = tk.Text(consoleFrame, height=10, borderwidth=2, bg="#FFFCEE", fg="black", wrap=tk.WORD)
consoleTextBox.grid(column=0, row=1)

# The player list is populated from detected login/logout messages.
playerListBoxLabel = tk.Label(serverGUIFrame, text="Players:", bg="cornsilk2")
playerListBoxLabel.grid(column=0, row=0, sticky=tk.W)

playerListBox = tk.Listbox(serverGUIFrame, bg="cornsilk2", selectmode=tk.SINGLE)
playerListBox.bind('<Double-1>', playerSelectedEvent)
playerListBox.grid(column=0, row=1, sticky=tk.W)

menuBar = tk.Menu(homeWindow)
homeWindow.config(menu=menuBar)

updateConsole()
homeWindow.protocol("WM_DELETE_WINDOW", onClose)
homeWindow.mainloop()
