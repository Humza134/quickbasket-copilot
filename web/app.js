"use strict";
const $ = selector => document.querySelector(selector);
const login = $("#login"), dialog = $("dialog"), draft = $("#message");
const transcript = $("#history"), notice = $("#notice");
let token = "", chatId = "", name = "", ticketLoad = 0;

function add(parent, tag, text, cls = "") {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  parent.append(node);
  return node;
}

async function request(route, body) {
  const headers = {};
  if (route !== "login") headers.Authorization = "Bearer " + token;
  if (body) headers["Content-Type"] = "application/json";
  const response = await fetch("/api/" + route, {
    method: route === "tickets" ? "GET" : "POST",
    mode: "same-origin", redirect: "error", cache: "no-store",
    headers, body: JSON.stringify(body), signal: AbortSignal.timeout(60000)
  });
  if (!response.ok) throw response.status;
  return response.json();
}

function busy(value) {
  $("#typing").hidden = !value;
  $("#composer button").disabled = $("#person").disabled = draft.readOnly = value;
}

function newChat() {
  // Phone testing over a local HTTP network may lack randomUUID.
  chatId = crypto.randomUUID?.() ?? crypto.getRandomValues(new Uint32Array(4)).join("-");
  transcript.replaceChildren();
  notice.textContent = draft.value = "";
  busy(false);
  add(transcript, "p", "Hi " + name + ", how can we help?", "greeting");
  draft.focus();
}

function clearSession(reason = "") {
  token = chatId = name = "";
  ticketLoad++;
  dialog.close();
  $("#list").replaceChildren();
  transcript.replaceChildren();
  busy(false);
  draft.value = notice.textContent = "";
  $("#chat").hidden = $("nav").hidden = true;
  $("#welcome").hidden = false;
  login.reset();
  $("#error").textContent = reason;
  $("#customer").focus();
}

const expired = "Your session expired. Please log in again.";
const offline = "Could not connect. Check your connection and try again.";
login.onsubmit = async event => {
  event.preventDefault();
  const customer_id = $("#customer").value.trim();
  const button = $("#login button");
  if (button.disabled) return;
  if (!customer_id) {
    $("#error").textContent = "Enter your customer ID.";
    return;
  }
  button.disabled = true;
  $("#error").textContent = "";
  const result = request("login", {customer_id, last4: $("#digits").value});
  $("#digits").value = "";
  try {
    const session = await result;
    name = session.name;
    token = session.token;
    login.reset();
    $("#welcome").hidden = true;
    $("#chat").hidden = $("nav").hidden = false;
    newChat();
  } catch (status) {
    clearSession(status === 401 ? "Wrong customer ID or digits." :
      status === 429 ? "Too many attempts. Please wait 10 minutes." : offline);
  } finally {
    button.disabled = false;
  }
};

function ticketBadge(parent, ticket) {
  const card = add(parent, "div", "", "badge");
  add(card, "strong", ticket.ticket_id);
  add(card, "span", ticket.status);
  return card;
}

function renderAnswer({reply, sources, ticket}) {
  const turn = add(transcript, "article", "");
  add(turn, "strong", "QuickBasket");
  const promise = "Our team replies within 24 hours.";
  const suffix = ticket && ticket.ticket_id + " (" + ticket.status + "). " + promise;
  if (ticket && reply.endsWith(suffix)) reply = reply.slice(0, -suffix.length);
  if (ticket) reply = reply.replaceAll(promise, "");
  if (reply.trim()) add(turn, "p", reply.trim());
  if (sources?.length) {
    add(turn, "small", "Sources");
    for (const source of sources) add(turn, "span", source, "chip");
  }
  if (ticket) add(ticketBadge(turn, ticket), "p", promise);
}

async function send(handover) {
  if (!token || draft.readOnly) return;
  const message = handover ? "Talk to a person" : draft.value;
  if (!message.trim() || [...message].length > 1000) {
    notice.textContent = "Enter a message of 1 to 1,000 characters.";
    return;
  }
  const id = chatId;
  busy(true);
  notice.textContent = "";
  const turn = add(transcript, "article", "", "mine");
  add(turn, "strong", "You");
  add(turn, "p", message);
  if (!handover) draft.value = "";
  transcript.scrollTop = transcript.scrollHeight;
  try {
    const answer = await request("chat", {chat_id: id, message});
    if (id !== chatId) return;
    if (answer.chat_id !== id) throw new Error();
    renderAnswer(answer);
  } catch (status) {
    if (id !== chatId) return;
    if (status === 401) return clearSession(expired);
    if (!handover) draft.value = message;
    if (status === 429) {
      turn.remove();
      notice.textContent = "Message limit reached. Please wait a few minutes and retry.";
    } else {
      add(turn, "small", "Delivery unconfirmed");
      notice.textContent = "Connection interrupted. Check My tickets before repeating a request.";
    }
  } finally {
    if (id === chatId) {
      busy(false);
      transcript.scrollTop = transcript.scrollHeight;
    }
  }
}

$("#composer").onsubmit = event => {
  event.preventDefault();
  send(false);
};
$("#person").onclick = () => send(true);
$("#fresh").onclick = newChat;

async function openTickets() {
  const load = ++ticketLoad;
  const list = $("#list");
  list.textContent = "Loading…";
  $("#retry").hidden = true;
  if (!dialog.open) dialog.showModal();
  try {
    const {tickets} = await request("tickets");
    if (load !== ticketLoad) return;
    list.textContent = tickets.length ? "" : "No tickets yet";
    for (const past of [false, true]) {
      const group = tickets.filter(t => ["resolved", "closed"].includes(t.status) === past);
      if (group.length) add(list, "h3", past ? "Past" : "Active");
      for (const ticket of group) {
        const card = ticketBadge(list, ticket);
        if (ticket.order_id) add(card, "p", "Order " + ticket.order_id);
        add(card, "p", ticket.summary);
        add(card, "p", ticket.staff_reply ? "Staff reply: " + ticket.staff_reply : "No staff reply yet");
      }
    }
  } catch (status) {
    if (load !== ticketLoad) return;
    if (status === 401) return clearSession(expired);
    list.textContent = offline;
    $("#retry").hidden = false;
  }
}

$("#tickets").onclick = $("#retry").onclick = openTickets;
$("#close").onclick = () => dialog.close();
$("#logout").onclick = async () => {
  const result = request("logout");
  clearSession("Logging out…");
  $("#login button").disabled = true;
  try {
    await result;
    $("#error").textContent = "";
  } catch {
    $("#error").textContent = "Signed out here. Server sign-out could not be confirmed.";
  } finally {
    $("#login button").disabled = false;
  }
};
window.addEventListener("pageshow", event => {
  if (event.persisted) clearSession();
});
