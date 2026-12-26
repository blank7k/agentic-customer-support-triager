"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { useAuth } from "@/contexts/AuthContext";

export interface ChatMessage {
  id: string;
  sender: "customer" | "agent" | "system";
  content: string;
  timestamp: string;
}

export function useWebSocketChat(threadId: string) {
  const { session } = useAuth();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isProcessing, setIsProcessing] = useState(false);
  const [reconnectCount, setReconnectCount] = useState(0);
  const [activity, setActivity] = useState<string[]>([]);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [conversationStatus, setConversationStatus] = useState<"active" | "pending_approval" | "completed" | "rejected">("active");
  const [connectionState, setConnectionState] = useState<"connecting" | "connected" | "disconnected">("disconnected");
  const [error, setError] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);

  // Initialize and hook WebSocket lifecycle
  useEffect(() => {
    if (!threadId || !session?.access_token) {
      return;
    }

    // Build WS connection URL mapping current HTTP address
    const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    const wsBaseUrl = apiBaseUrl.replace(/^http/, "ws");
    const wsUrl = `${wsBaseUrl}/api/v1/chat/ws/${threadId}`;

    const token = session.access_token;
    let attempts = 0;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let stopped = false;

    function connect() {
      if (stopped) return;
      queueMicrotask(() => {
        if (wsRef.current === ws && ws.readyState === WebSocket.CONNECTING) {
          setConnectionState("connecting");
          setError(null);
        }
      });

      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        ws.send(JSON.stringify({token}));
        setError(null);
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          const eventType = data.event;

          if (eventType === "ready") {
            if (attempts > 0) setReconnectCount(n => n + 1);
            attempts = 0;
            setConnectionState("connected");
          }
          if (eventType === "status") {
            setIsProcessing(true);
            const labels: Record<string, string> = {
              planner_node: "Checking your request...", shipping_node: "Checking delivery...",
              refund_node: "Checking the return policy...", billing_node: "Checking the invoice..."
            };
            const label = labels[data.node] || "Preparing a reply...";
            setStatusMessage(label);
            setActivity(previous => previous.at(-1) === label ? previous : [...previous, label].slice(-8));
          } else if (eventType === "interrupt") {
            setIsProcessing(false);
            setStatusMessage(null);
            setConversationStatus("pending_approval");

            // Append system message alerting customer of HITL review
            const alertMsg: ChatMessage = {
              id: `sys-${Date.now()}`,
              sender: "system",
              content: `Review Required: ${data.content || "Your request requires manager approval before completion."}`,
              timestamp: new Date().toLocaleTimeString(),
            };
            setMessages((prev) => [...prev, alertMsg]);
          } else if (eventType === "completion") {
            setIsProcessing(false);
            setStatusMessage(null);

            const agentMsg: ChatMessage = {
              id: `agent-${Date.now()}`,
              sender: "agent",
              content: data.content || "",
              timestamp: new Date().toLocaleTimeString(),
            };
            setMessages((prev) => [...prev, agentMsg]);
          } else if (eventType === "error") {
            setIsProcessing(false);
            setStatusMessage(null);
            setError(data.content || "An error occurred during workflow execution");
          }
        } catch (err) {
          console.error("Failed to parse socket message frame:", err);
        }
      };

      ws.onerror = () => {
        setError("WebSocket connection error occurred.");
      };

      ws.onclose = (event) => {
        if (stopped || wsRef.current !== ws) return;
        wsRef.current = null;
        setIsProcessing(false);
        setStatusMessage(null);
        if (event.code === 1008) {
          setConnectionState("disconnected");
          setError("Session expired. Please sign in again.");
          return;
        }
        // Reauthenticate only. Never replay an unacknowledged request.
        setConnectionState("connecting");
        setError("Connection lost. Retrying automatically…");
        const delay = Math.min(1000 * 2 ** attempts, 15000);
        attempts = Math.min(attempts + 1, 5);
        retry = setTimeout(connect, delay);
      };
    }

    connect();
    return () => {
      stopped = true;
      clearTimeout(retry);
      const ws = wsRef.current;
      if (!ws) return;
      ws.onclose = ws.onerror = ws.onmessage = ws.onopen = null;
      if (wsRef.current === ws) wsRef.current = null;
      if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
        ws.close();
      }
    };
  }, [threadId, session]);

  // Expose triggers
  const sendMessage = useCallback((content: string) => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      setError("Unable to send message: socket is not connected.");
      return false;
    }

    // Append client message locally
    const clientMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      sender: "customer",
      content,
      timestamp: new Date().toLocaleTimeString(),
    };

    setMessages((prev) => [...prev, clientMsg]);
    setIsProcessing(true);
    setActivity([]);
    setStatusMessage("Sending message...");
    setError(null);

    // Send payload
    wsRef.current.send(JSON.stringify({ content }));
    return true;
  }, []);

  return {
    messages,
    setMessages,
    isProcessing,
    activity,
    statusMessage,
    conversationStatus,
    setConversationStatus,
    reconnectCount,
    connectionState,
    error,
    sendMessage
  };
}
