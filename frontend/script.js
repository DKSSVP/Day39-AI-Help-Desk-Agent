const ticketList = document.getElementById("ticketList");
const ticketCount = document.getElementById("ticketCount");
const healthDot = document.getElementById("healthDot");
const healthText = document.getElementById("healthText");

const draftPlaceholder = document.getElementById("draftPlaceholder");
const draftContent = document.getElementById("draftContent");

let selectedTicket = null;
let currentDraft = null;

async function api(url, options = {}) {
    const response = await fetch(url, {
        headers: {
            "Content-Type": "application/json"
        },
        ...options
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        const message = typeof data.detail === "string"
            ? data.detail
            : "Request failed.";

        throw new Error(message);
    }

    return data;
}

function safeText(value) {
    const element = document.createElement("span");
    element.textContent = value || "";
    return element.innerHTML;
}

async function checkHealth() {
    try {
        const data = await api("/api/health");

        if (data.database_configured && data.groq_configured) {
            healthDot.classList.add("online");
            healthText.textContent = "Services connected";
        } else {
            healthDot.classList.remove("online");
            healthText.textContent = "Configuration incomplete";
        }

    } catch (error) {
        healthDot.classList.remove("online");
        healthText.textContent = "Service unavailable";
    }
}

async function loadTickets() {
    ticketList.innerHTML =
        '<div class="empty">Loading unassigned tickets...</div>';

    try {
        const data = await api("/api/tickets/unassigned");

        ticketCount.textContent = data.count;

        if (data.tickets.length === 0) {
            ticketList.innerHTML =
                '<div class="empty">No unassigned open tickets found.</div>';
            return;
        }

        ticketList.innerHTML = data.tickets.map(ticket => `
            <article
                class="ticket-card ${
                    selectedTicket === ticket.ticket_id ? "selected" : ""
                }"
                data-id="${ticket.ticket_id}"
            >
                <h3>${safeText(ticket.subject || "No subject")}</h3>

                <p>
                    ${safeText(
                        ticket.latest_customer_message ||
                        "No customer message found."
                    )}
                </p>

                <div class="meta">
                    <span class="ticket-number">
                        #${safeText(ticket.number)}
                    </span>

                    <span>
                        ${safeText(ticket.customer_name || "Customer")}
                    </span>
                </div>
            </article>
        `).join("");

        ticketList.querySelectorAll(".ticket-card").forEach(card => {
            card.addEventListener("click", () => {
                selectTicket(Number(card.dataset.id));
            });
        });

    } catch (error) {
        ticketList.innerHTML =
            `<div class="empty">${safeText(error.message)}</div>`;

        ticketCount.textContent = "—";
    }
}

async function selectTicket(ticketId) {
    selectedTicket = ticketId;
    currentDraft = null;

    ticketList.querySelectorAll(".ticket-card").forEach(card => {
        card.classList.toggle(
            "selected",
            Number(card.dataset.id) === ticketId
        );
    });

    draftContent.classList.add("hidden");
    draftPlaceholder.classList.remove("hidden");

    draftPlaceholder.innerHTML = `
        <div class="placeholder-icon">✦</div>
        <h3>Generating AI response...</h3>
        <p>Groq AI is analysing the actual customer ticket.</p>
    `;

    try {
        const data = await api(
            `/api/tickets/${ticketId}/draft`,
            { method: "POST" }
        );

        currentDraft = data;

        document.getElementById("draftTicketNumber").textContent =
            `TICKET #${data.ticket_number}`;

        document.getElementById("draftSubject").textContent =
            data.subject || "No subject";

        document.getElementById("customerMessage").textContent =
            data.customer_message || "";

        document.getElementById("aiResponse").value =
            data.ai_response || "";

        document.getElementById("usageInfo").textContent =
            data.usage?.total_tokens
                ? `Groq tokens used: ${data.usage.total_tokens}`
                : "";

        document.getElementById("actionMessage").textContent = "";

        draftPlaceholder.classList.add("hidden");
        draftContent.classList.remove("hidden");

    } catch (error) {
        draftPlaceholder.innerHTML = `
            <div class="placeholder-icon">!</div>
            <h3>Response generation failed</h3>
            <p>${safeText(error.message)}</p>
        `;
    }
}

document.getElementById("refreshBtn")
    .addEventListener("click", loadTickets);

document.getElementById("copyBtn")
    .addEventListener("click", async () => {

        const answer = document.getElementById("aiResponse")
            .value.trim();

        if (!answer) {
            return;
        }

        try {
            await navigator.clipboard.writeText(answer);

            document.getElementById("actionMessage").textContent =
                "Response copied successfully.";

        } catch (error) {
            document.getElementById("aiResponse").select();
            document.execCommand("copy");

            document.getElementById("actionMessage").textContent =
                "Response copied. Paste it into osTicket.";
        }
    });

document.getElementById("openTicketBtn")
    .addEventListener("click", async () => {

        if (!currentDraft) {
            return;
        }

        const answer = document.getElementById("aiResponse")
            .value.trim();

        if (!answer) {
            document.getElementById("actionMessage").textContent =
                "Please enter a response first.";
            return;
        }

        try {
            await navigator.clipboard.writeText(answer);

            document.getElementById("actionMessage").textContent =
                "Response copied. Paste it into the osTicket reply box.";

        } catch (error) {
            document.getElementById("actionMessage").textContent =
                "Clipboard unavailable. Use Copy Response first.";
        }

        window.open(
            currentDraft.staff_url,
            "_blank",
            "noopener"
        );
    });

checkHealth();
loadTickets();