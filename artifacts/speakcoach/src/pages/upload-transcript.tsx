import { useState } from "react";
import { useLocation } from "wouter";
import { PageTransition } from "@/components/page-transition";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { UploadCloud, FileText, ArrowLeft } from "lucide-react";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:5000";

const ACCEPTED_TYPES = [
  ".txt",
  ".pdf",
  ".doc",
  ".docx",
  ".md",
  ".rtf",
  ".vtt",
  ".srt",
].join(",");

export default function UploadTranscriptPage() {
  const [, setLocation] = useLocation();
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [overallScore, setOverallScore] = useState<number | null>(null);

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const selected = event.target.files?.[0];
    setError(null);
    setSuccess(null);
    setFile(selected ?? null);
  };

  const handleUpload = async () => {
    if (!file) {
      setError("Please choose a transcript file to upload.");
      return;
    }

    setError(null);
    setSuccess(null);
    setOverallScore(null);
    setUploading(true);

    try {
      const formData = new FormData();
      formData.append("file", file);
      const token = localStorage.getItem("speakstride_token");

      const res = await fetch(`${API_BASE}/api/transcripts/process`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
        body: formData,
      });

      const data = await res.json();

      if (!res.ok) {
        setError(data?.message || "Upload failed. Please try again.");
        return;
      }

      if (data?.session_id) {
        setLocation(`/sessions/${data.session_id}`);
      } else {
        setSuccess("Transcript uploaded and analyzed successfully.");
      }
    } catch {
      setError("Unable to reach the server. Check that the backend is running.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <PageTransition className="max-w-3xl mx-auto pt-10">
      <button
        onClick={() => setLocation("/practice")}
        className="mb-6 inline-flex items-center text-sm text-muted-foreground hover:text-foreground transition-colors"
      >
        <ArrowLeft className="h-4 w-4 mr-1" />
        Back to practice modes
      </button>

      <div className="mb-8">
        <h1 className="text-3xl font-display font-bold mb-2 text-foreground">
          Upload a Transcript
        </h1>
        <p className="text-muted-foreground">
          Import transcripts from interviews, presentations, or calls in a variety of formats.
        </p>
      </div>

      <Card className="glass-card border-border">
        <CardContent className="p-8">
          <div
            className="border border-dashed border-border rounded-xl p-8 flex flex-col items-center justify-center text-center bg-muted/30"
          >
            <div className="mb-4 h-16 w-16 rounded-2xl bg-primary/10 flex items-center justify-center">
              <UploadCloud className="h-8 w-8 text-primary" />
            </div>
            <h2 className="text-xl font-semibold mb-2 text-foreground">
              Drag & drop your transcript
            </h2>
            <p className="text-sm text-muted-foreground mb-4">
              Supported formats: TXT, PDF, DOC, DOCX, RTF, MD, VTT, SRT. Full auto-analysis: TXT, MD, RTF, VTT, SRT, DOCX.
            </p>

            <label className="relative inline-flex items-center justify-center px-4 py-2 rounded-md bg-primary text-primary-foreground text-sm font-medium cursor-pointer hover:bg-primary/90 transition-colors">
              <FileText className="h-4 w-4 mr-2" />
              <span>Choose a file</span>
              <input
                type="file"
                className="absolute inset-0 opacity-0 cursor-pointer"
                accept={ACCEPTED_TYPES}
                onChange={handleFileChange}
              />
            </label>

            {file && (
              <div className="mt-4 text-sm text-muted-foreground">
                <span className="font-medium text-foreground">{file.name}</span>
                <span className="ml-2">
                  ({(file.size / 1024).toFixed(1)} KB)
                </span>
              </div>
            )}
          </div>

          {error && (
            <p className="mt-4 text-sm text-destructive">
              {error}
            </p>
          )}
          {success && (
            <p className="mt-4 text-sm text-emerald-500">
              {success}
            </p>
          )}
          {overallScore !== null && (
            <p className="mt-2 text-sm text-foreground">
              Overall score: <span className="font-semibold">{overallScore}</span>/100
            </p>
          )}

          <div className="mt-6 flex justify-end">
            <Button
              onClick={handleUpload}
              disabled={uploading}
              className="rounded-lg"
            >
              {uploading ? "Uploading..." : "Upload & Analyze"}
            </Button>
          </div>
        </CardContent>
      </Card>
    </PageTransition>
  );
}

