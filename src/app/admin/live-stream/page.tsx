"use client";
import Title from "@/components/Title";
import { sendBrowserNotification } from "@/utils/browserNotification";
import axios from "axios";
import { useEffect, useState } from "react";

export default function LiveStreamAdminPage() {
  const [alertCount, setAlertCount] = useState(0);

  const fetchInitialCount = async () => {
    try {
      const res = await axios.get("/api/security/email-alert");
      setAlertCount(res.data.count ?? 0);
    } catch (error) {
      console.error("Error fetching initial alert count:", error);
    }
  };

  useEffect(() => {
    fetchInitialCount();
  }, []);

  const handleStartStream = async () => {
    try {
      await axios.get("/api/start-stream");
    } catch (error) {
      console.error("Error starting live stream:", error);
    }
  };

  useEffect(() => {
    const interval = setInterval(async () => {
      try {
        const res = await axios.get("/api/security/email-alert");
        const nextCount = res.data.count ?? 0;

        if (nextCount > alertCount) {
          setAlertCount(nextCount);
          sendBrowserNotification(
            "🚨 Security Alert",
            "Unauthorized person detected. Email alert sent."
          );
        }
      } catch (error) {
        // Avoid runtime error overlay on transient network failures.
        console.error("Error polling alert count:", error);
      }
    }, 3000);

    return () => clearInterval(interval);
  }, [alertCount]);
  return (
    <>
      <Title
        title="Live Stream Management"
        subtitle="You can watch your soldiers and detect any unknown faces in real-time"
      />
      <div className="mx-auto max-w-3xl bg-base-300 rounded-4xl w-full h-96 overflow-hidden flex items-center justify-center flex-col">
        <span className="text-2xl">
          Click on the below button to start live streaming
        </span>
        <button className="btn btn-primary mt-6" onClick={handleStartStream}>
          Start Live Stream
        </button>
      </div>
    </>
  );
}
