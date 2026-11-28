# Desktop control

Use the \`desktop\` profile on each machine with a graphical session. Open Eyes exposes standard MCP tools over stdio or Streamable HTTP. Tool availability depends on the MCP client and the controls exposed by the app.

| Session | Semantic controls | Screen and input |
| --- | --- | --- |
| Windows interactive desktop | UI Automation, including compatible browser and Windows app controls | Screenshots, pointer and keyboard in the signed-in desktop |
| Linux X11 | AT-SPI for apps that expose accessibility | X11 capture and input. \`wmctrl\` and \`xdotool\` support window targeting. |
| Linux Wayland | AT-SPI for apps that expose accessibility | Compositor-specific capture and injection are outside the current backend. |
| macOS | Existing AXUIElement backend | Grant Accessibility and Screen Recording to the process that hosts Open Eyes. |
| Headless SSH or Proxmox | Operations profiles | Desktop controls require a graphical user session. |

On Ubuntu install \`python3-pyatspi\`, \`at-spi2-core\`, \`wmctrl\`, and \`xdotool\`. Make the distro Python packages available to Open Eyes by creating its venv with \`/usr/bin/python3 -m venv --system-site-packages .venv\`. Install \`.[ocr]\` for optional RapidOCR. Launch from the same graphical login so Open Eyes can use the session D-Bus and display.

Use \`list_windows\` and an explicit \`window_title\`, then \`find_element\` and \`click_element\`. Give duplicate controls a role or an index. Capture a new screenshot before coordinate input. On Linux, native AT-SPI activation can work without screen scraping when the app supplies the appropriate action.

## Remote desktops

For semantic control on a remote host, launch Open Eyes from that host's signed-in desktop. Use one named MCP connection per host. Keep the server on loopback, use a unique bearer token stored outside the command line, and forward a local port over SSH.

\`\`\`text
# In the target desktop's graphical login with OPEN_EYES_TOKEN already set.
open-eyes serve-http --host 127.0.0.1 --port 8766 --profiles desktop --idle-timeout 300

# On the controlling machine. The call uses the target desktop's session.
ssh -NT -L 127.0.0.1:18766:127.0.0.1:8766 desktop-user@desktop-host
\`\`\`

Point a Streamable HTTP MCP client at \`http://127.0.0.1:18766/mcp\`, with \`Authorization: Bearer <token>\` in the client configuration. Stop or close the SSH process when finished. With the idle limit, authenticated requests refresh the timer and active requests can finish before shutdown. Open Eyes never needs an internet-facing listener for this setup.

You can also use Open Eyes on Windows to launch an installed Remote Desktop client, select a configured host, and send pointer and keyboard input into the connected viewport. A viewer displays the remote desktop as pixels. For remote app names, elements, and actions identified by name, use the separate MCP connection to Open Eyes inside that remote desktop.

An SSH shell can be used for server inventory and terminal work. From the SSH login, a separate Open Eyes process would need access to the graphical session to operate its windows.
