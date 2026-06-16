// =====================================================
// 🚀 AI Realtime Event Bus (Runway / Pika Style)
// =====================================================

class EventBus {

    constructor() {

        // event -> handlers
        this.events = {};

        // debug mode
        this.debug = true;
    }

    // =====================================================
    // 🧠 subscribe
    // =====================================================
    on(eventName, callback) {

        if (!this.events[eventName]) {
            this.events[eventName] = [];
        }

        this.events[eventName].push(callback);

        if (this.debug) {
            console.log(`[EventBus] subscribed -> ${eventName}`);
        }

        // return unsubscribe function
        return () => this.off(eventName, callback);
    }

    // =====================================================
    // 🧠 unsubscribe
    // =====================================================
    off(eventName, callback) {

        const list = this.events[eventName];

        if (!list) return;

        this.events[eventName] = list.filter(cb => cb !== callback);
    }

    // =====================================================
    // 🚀 emit (core runtime)
    // =====================================================
    emit(eventName, data) {

        const handlers = this.events[eventName];

        if (!handlers || handlers.length === 0) return;

        if (this.debug) {
            console.log(`[EventBus] emit -> ${eventName}`, data);
        }

        handlers.forEach(fn => {
            try {
                fn(data);
            } catch (e) {
                console.error(`[EventBus] handler error -> ${eventName}`, e);
            }
        });
    }

    // =====================================================
    // 🧠 clear event
    // =====================================================
    clear(eventName) {

        if (eventName) {
            delete this.events[eventName];
        } else {
            this.events = {};
        }
    }

    // =====================================================
    // 📡 once (one-time listener)
    // =====================================================
    once(eventName, callback) {

        const wrapper = (data) => {
            callback(data);
            this.off(eventName, wrapper);
        };

        this.on(eventName, wrapper);
    }

    // =====================================================
    // 📊 debug snapshot
    // =====================================================
    snapshot() {

        return Object.keys(this.events).map(k => ({
            event: k,
            listeners: this.events[k].length
        }));
    }

    // =====================================================
    // 🧠 bind websocket stream helper
    // =====================================================
    bindWS(wsInstance) {

        wsInstance.onmessage = (msg) => {

            try {

                const data = JSON.parse(msg.data);

                // =========================================
                // normalize backend event format
                // =========================================
                const eventType = data.type;
                const payload = data;

                // 🚀 forward to runtime bus
                this.emit(eventType, payload);

            } catch (e) {
                console.error("[EventBus] WS parse error", e);
            }
        };
    }
}


// =====================================================
// 🚀 Singleton Export (global runtime bus)
// =====================================================
const eventBus = new EventBus();

export default eventBus;
