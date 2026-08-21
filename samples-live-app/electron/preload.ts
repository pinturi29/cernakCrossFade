import { contextBridge } from 'electron'

// Expose minimal API surface to renderer
contextBridge.exposeInMainWorld('electronAPI', {
  platform: process.platform,
})
