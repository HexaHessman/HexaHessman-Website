// POST /api/enquiry: the contact form. Sends the enquiry straight to the HexaHessman inbox through their own
// Google Workspace mail server (no outside form service: FormSubmit went down on 2026-12-07 and took the form with it).
// Environment (set on Vercel):
//   SMTP_USER   the Google Workspace mailbox that sends, e.g. inquiry@hexahessman.com
//   SMTP_PASS   an App Password for that mailbox (Google Account > Security > App passwords)
//   ENQUIRY_TO  optional, where enquiries go (default inquiry@hexahessman.com); several can be comma separated
//   SMTP_HOST / SMTP_PORT / SMTP_SECURE  optional, default smtp.gmail.com / 465 / true
// The page sends JSON (the attachment as base64). A plain form post (no JavaScript) also works, without the attachment.
const tls = require("tls");
const net = require("net");
const { env, json, readRaw } = require("./_lib");

const TO = () => (env.ENQUIRY_TO || "inquiry@hexahessman.com").split(",").map(s => s.trim()).filter(Boolean);
const MAX_FILE = 3 * 1024 * 1024;   // Vercel takes request bodies up to 4.5 MB; base64 adds a third
const FIELDS = [["name", "Full name"], ["company", "Company"], ["email", "Company email"], ["phone", "Phone"],
                ["country", "Country"], ["enquiring", "Enquiring about"], ["product", "Product group / principal"], ["item", "Product"],
                ["quantity", "Quantity, destination port & Incoterm"], ["message", "Message"]];

const clean = (v, max) => String(v == null ? "" : v).replace(/\r\n?/g, "\n").slice(0, max).trim();
const oneLine = v => v.replace(/[\r\n]+/g, " ");
const b64 = s => Buffer.from(s, "utf8").toString("base64");
const wrap = s => s.replace(/.{1,76}/g, "$&\r\n");
const hdr = s => /^[\x20-\x7e]*$/.test(s) ? s : `=?UTF-8?B?${b64(s)}?=`;
const escHtml = s => s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const okEmail = v => /^[^\s@<>",;]+@[^\s@<>",;]+\.[^\s@<>",;]{2,}$/.test(v);

function buildMessage(f, file, from, to) {
  const rows = FIELDS.filter(([k]) => f[k]);
  const text = rows.map(([k, label]) => `${label}:\n${f[k]}\n`).join("\n") + (file ? `\nAttachment: ${file.name}\n` : "");
  const html = `<table cellpadding="8" style="border-collapse:collapse;font:14px Arial,sans-serif">` +
    rows.map(([k, label]) => `<tr><th align="left" valign="top" style="background:#f2f2f2;border:1px solid #ddd;white-space:nowrap">${escHtml(label)}</th>` +
      `<td style="border:1px solid #ddd">${escHtml(f[k]).replace(/\n/g, "<br>")}</td></tr>`).join("") + `</table>`;
  const id = Date.now().toString(36) + Math.random().toString(36).slice(2);
  const mixed = "mx" + id, alt = "al" + id;
  const subject = `New website enquiry: ${f.name}, ${f.company}` + (f.enquiring ? ` (${f.enquiring})` : "");
  const head = [
    `From: ${hdr("HexaHessman Website")} <${from}>`,
    `To: ${to.join(", ")}`,
    `Reply-To: ${hdr(f.name)} <${f.email}>`,
    `Subject: ${hdr(oneLine(subject))}`,
    `Date: ${new Date().toUTCString().replace("GMT", "+0000")}`,
    `Message-ID: <${id}@hexahessman.com>`,
    "MIME-Version: 1.0",
    `Content-Type: multipart/mixed; boundary="${mixed}"`,
  ];
  const parts = [
    `--${mixed}`, `Content-Type: multipart/alternative; boundary="${alt}"`, "",
    `--${alt}`, "Content-Type: text/plain; charset=UTF-8", "Content-Transfer-Encoding: base64", "", wrap(b64(text)),
    `--${alt}`, "Content-Type: text/html; charset=UTF-8", "Content-Transfer-Encoding: base64", "", wrap(b64(html)),
    `--${alt}--`, "",
  ];
  if (file) {
    const nm = hdr(file.name);
    parts.push(`--${mixed}`, `Content-Type: ${file.type || "application/octet-stream"}; name="${nm}"`, "Content-Transfer-Encoding: base64",
      `Content-Disposition: attachment; filename="${nm}"`, "", wrap(file.data.toString("base64")));
  }
  parts.push(`--${mixed}--`, "");
  return head.join("\r\n") + "\r\n\r\n" + parts.join("\r\n");
}

// A small SMTP client: implicit TLS on 465 (or plain, for local tests), AUTH PLAIN, one message.
function sendMail({ host, port, secure, user, pass, from, to, data }) {
  return new Promise((resolve, reject) => {
    const sock = secure ? tls.connect({ host, port, servername: host }) : net.connect({ host, port });
    let buf = "", waiting = null;
    const fail = e => { sock.destroy(); reject(e); };
    sock.setTimeout(20000, () => fail(new Error("Mail server timed out")));
    sock.on("error", fail);
    sock.on("data", d => {
      buf += d.toString("utf8");
      const m = buf.match(/(?:^|\r\n)(\d{3}) [^\r\n]*\r\n$/);
      if (m && waiting) { const w = waiting, text = buf; waiting = null; buf = ""; w(+m[1], text); }
    });
    const step = (line, want) => new Promise((ok, no) => {
      waiting = (code, text) => (want.includes(code) ? ok(text) : no(new Error(`Mail server said: ${text.trim().slice(0, 200)}`)));
      if (line != null) sock.write(line + "\r\n");
    });
    (async () => {
      await step(null, [220]);
      await step("EHLO hexahessman.com", [250]);
      await step("AUTH PLAIN " + Buffer.from(`\0${user}\0${pass}`).toString("base64"), [235]);
      await step(`MAIL FROM:<${from}>`, [250]);
      for (const r of to) await step(`RCPT TO:<${r}>`, [250, 251]);
      await step("DATA", [354]);
      await step(data.replace(/\r\n\./g, "\r\n..") + "\r\n.", [250]);
      sock.end("QUIT\r\n");
      resolve();
    })().catch(fail);
  });
}

async function readForm(req) {
  const type = String(req.headers["content-type"] || "");
  if (req.body && typeof req.body === "object" && !Buffer.isBuffer(req.body)) return { body: req.body, plain: !type.includes("json") };
  const raw = req.body != null ? String(req.body) : (await readRaw(req)).toString("utf8");
  if (type.includes("application/x-www-form-urlencoded")) return { body: Object.fromEntries(new URLSearchParams(raw)), plain: true };
  try { return { body: JSON.parse(raw || "{}"), plain: false }; } catch (e) { return { body: {}, plain: false }; }
}

async function handler(req, res) {
  if (req.method !== "POST") return json(res, 405, { error: "POST only" });
  const { body, plain } = await readForm(req);
  const back = (ok) => { res.statusCode = 303; res.setHeader("Location", ok ? "/contact/?sent=1#quote" : "/contact/?failed=1#quote"); res.end(); };
  if (clean(body._honey, 200)) return plain ? back(true) : json(res, 200, { ok: true });   // a bot filled the hidden field

  const f = {};
  for (const [k] of FIELDS) f[k] = clean(body[k], k === "message" ? 8000 : 300);
  f.name = oneLine(f.name); f.company = oneLine(f.company); f.email = oneLine(f.email);
  const missing = ["name", "company", "email", "message"].filter(k => !f[k]);
  if (missing.length || !okEmail(f.email)) return plain ? back(false) : json(res, 400, { error: "Please fill in your name, company, a valid company email and your message." });

  let file = null;
  const a = body.attachment;
  if (a && a.data) {
    const data = Buffer.from(String(a.data), "base64");
    if (data.length > MAX_FILE) return json(res, 413, { error: "The attachment is larger than 3 MB." });
    file = { name: oneLine(clean(a.name, 150)).replace(/["\\]/g, "") || "attachment", type: /^[\w.+-]+\/[\w.+-]+$/.test(a.type || "") ? a.type : "", data };
  }

  if (!env.SMTP_USER || !env.SMTP_PASS) return plain ? back(false) : json(res, 503, { error: "The enquiry form is not connected to the mailbox yet." });
  const from = env.SMTP_USER, to = TO();
  try {
    await sendMail({
      host: env.SMTP_HOST || "smtp.gmail.com", port: +(env.SMTP_PORT || 465), secure: env.SMTP_SECURE !== "false",
      user: env.SMTP_USER, pass: env.SMTP_PASS, from, to, data: buildMessage(f, file, from, to),
    });
  } catch (e) {
    console.error("enquiry: send failed:", e.message);
    return plain ? back(false) : json(res, 502, { error: "The enquiry could not be sent just now." });
  }
  return plain ? back(true) : json(res, 200, { ok: true });
}

module.exports = handler;
module.exports.buildMessage = buildMessage;
module.exports.sendMail = sendMail;
