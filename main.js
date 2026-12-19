// OmniReach desktop shell (Electron + Bun).
const { app, BrowserWindow, ipcMain, session } = require("electron");
const path = require("path");

// Optional separate data folder (used for test runs).
if (process.env.OMNI_USER_DATA) {
  app.setPath("userData", process.env.OMNI_USER_DATA);
}

function createWindow() {
  const win = new BrowserWindow({
    width: 1200,
    height: 800,
    minWidth: 900,
    minHeight: 600,
    title: "OmniReach",
    backgroundColor: "#0f1220",
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      webviewTag: true
    }
  });

  win.loadFile(path.join(__dirname, "renderer", "index.html"));
}

// Remove the saved login data of a deleted account.
ipcMain.handle("omni:clear-partition", async (_event, partition) => {
  if (typeof partition !== "string" || !partition.startsWith("persist:rubika-")) {
    return false;
  }
  const ses = session.fromPartition(partition);
  await ses.clearStorageData();
  await ses.clearCache();
  return true;
});

app.whenReady().then(() => {
  createWindow();
  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});
