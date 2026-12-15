import { useCallback, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Upload, FileText, Loader2, CheckCircle2, AlertCircle, Sparkles } from "lucide-react";
import { uploadResume } from "@/api/resumes";
import type { ApiErrorPayload } from "@/api/client";
import type { ResumeUploadResponse } from "@/types";
import { validateResumeFile } from "@/utils/validateResumeFile";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import { ScoreRing } from "@/components/design/ScoreRing";
import ExtractionResultsPanel from "@/components/ExtractionResultsPanel";
import { AutoScreenMatchesPanel } from "@/components/candidate/AutoScreenMatchesPanel";
import { DomainRoutingAuditPanel } from "@/components/candidate/DomainRoutingAuditPanel";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";
import { twGradients } from "@/styles/tailwind-gradients";

type UploadState = "idle" | "uploading" | "success" | "error";

interface Props {
  onSuccess?: (result: ResumeUploadResponse) => void;
}

export default function ResumeUploadZone({ onSuccess }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [candidateName, setCandidateName] = useState("");
  const [email, setEmail] = useState("");
  const [state, setState] = useState<UploadState>("idle");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ResumeUploadResponse | null>(null);

  const pickFile = useCallback((file: File | undefined) => {
    if (!file) return;
    const check = validateResumeFile(file);
    if (!check.valid) {
      setError(check.error ?? "Invalid file");
      setSelectedFile(null);
      setState("error");
      return;
    }
    setError(null);
    setSelectedFile(file);
    setState("idle");
    setResult(null);
  }, []);

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragOver(false);
      pickFile(e.dataTransfer.files[0]);
    },
    [pickFile],
  );

  async function handleUpload() {
    if (!selectedFile) {
      setError("Please select a PDF or DOCX file.");
      setState("error");
      return;
    }
    setState("uploading");
    setError(null);
    setResult(null);
    try {
      const response = await uploadResume(
        selectedFile,
        candidateName || undefined,
        email || undefined,
      );
      setResult(response);
      setState("success");
      onSuccess?.(response);
    } catch (err) {
      const apiErr = err as ApiErrorPayload;
      setError(apiErr.message ?? "Upload failed");
      setState("error");
    }
  }

  const confidence = result?.extracted_details?.extraction_meta?.overall_confidence;

  return (
    <div className="space-y-6">
      <Card className="overflow-hidden border-dashed">
        <CardContent className="p-0">
          <motion.div
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={onDrop}
            onClick={() => inputRef.current?.click()}
            className={cn(
              "cursor-pointer p-10 text-center transition-all",
              dragOver && "bg-primary/5 ring-2 ring-primary ring-inset",
              selectedFile && "bg-muted/30",
            )}
            whileHover={{ scale: 1.005 }}
          >
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,.docx"
              hidden
              onChange={(e) => pickFile(e.target.files?.[0])}
            />
            <motion.div
              animate={state === "uploading" ? { rotate: 360 } : { rotate: 0 }}
              transition={state === "uploading" ? { repeat: Infinity, duration: 2, ease: "linear" } : {}}
              className={cn(
                "mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl shadow-lg shadow-indigo-500/30",
                twGradients.iconBrandBr,
              )}
            >
              {state === "uploading" ? (
                <Loader2 className="h-8 w-8 text-white" />
              ) : (
                <Upload className="h-8 w-8 text-white" />
              )}
            </motion.div>
            {selectedFile ? (
              <>
                <p className="text-lg font-semibold">{selectedFile.name}</p>
                <p className="mt-1 text-sm text-muted-foreground">
                  {(selectedFile.size / 1024).toFixed(1)} KB · click to replace
                </p>
              </>
            ) : (
              <>
                <p className="text-lg font-semibold">Drop resume to index candidate</p>
                <p className="mt-1 text-sm text-muted-foreground">
                  PDF or DOCX · AI extraction · ontology normalization
                </p>
              </>
            )}
          </motion.div>
        </CardContent>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
            Name override (optional)
          </label>
          <Input
            value={candidateName}
            onChange={(e) => setCandidateName(e.target.value)}
            placeholder="Candidate name"
          />
        </div>
        <div>
          <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
            Email override (optional)
          </label>
          <Input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="email@example.com"
          />
        </div>
      </div>

      <Button
        variant="gradient"
        size="lg"
        className="w-full sm:w-auto"
        onClick={handleUpload}
        disabled={state === "uploading" || !selectedFile}
      >
        {state === "uploading" ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" /> Processing intelligence…
          </>
        ) : (
          <>
            <Sparkles className="h-4 w-4" /> Extract &amp; auto-screen
          </>
        )}
      </Button>

      {state === "uploading" && (
        <div className="space-y-2">
          <Progress value={66} className="h-2" />
          <p className="text-xs text-muted-foreground">
            Extracting resume · ontology normalization · AI screening vs 2,000+ company roles
          </p>
        </div>
      )}

      <AnimatePresence>
        {state === "error" && error && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
          >
            <AlertCircle className="h-4 w-4 shrink-0" />
            {error}
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {state === "success" && result && (
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            className="space-y-6"
          >
            <Card className="border-emerald-500/30 bg-emerald-500/5">
              <CardHeader className="flex flex-row items-center gap-4 pb-2">
                <CheckCircle2 className="h-8 w-8 text-emerald-500" />
                <div className="flex-1">
                  <CardTitle>Candidate indexed</CardTitle>
                  <CardDescription>
                    Resume ID {result.resume_id} · {result.filename} · {result.pages} page
                    {result.pages !== 1 ? "s" : ""}
                  </CardDescription>
                </div>
                {confidence != null && (
                  <ScoreRing score={confidence * 100} size={72} label="Confidence" />
                )}
              </CardHeader>
              <CardContent className="flex flex-wrap gap-2">
                <Badge variant="success">{result.status}</Badge>
                <Badge variant="ai">
                  <FileText className="mr-1 h-3 w-3" />
                  Engine v3.1
                </Badge>
              </CardContent>
            </Card>

            <Tabs defaultValue="screening" className="w-full">
              <TabsList className="grid w-full grid-cols-2">
                <TabsTrigger value="screening">
                  AI screening ({result.auto_screen_matches?.length ?? 0})
                </TabsTrigger>
                <TabsTrigger value="intelligence">Resume intelligence</TabsTrigger>
              </TabsList>
              <TabsContent value="screening" className="mt-4 space-y-4">
                <DomainRoutingAuditPanel audit={result.domain_routing_audit} />
                <AutoScreenMatchesPanel
                  matches={result.auto_screen_matches ?? []}
                  processingMs={result.auto_screen_ms}
                  resumeId={result.resume_id}
                />
              </TabsContent>
              <TabsContent value="intelligence" className="mt-4 space-y-4">
                <div className="legacy-extraction overflow-hidden rounded-xl border border-border">
                  <ExtractionResultsPanel details={result.extracted_details} />
                </div>
                {result.text_preview && (
                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">Document preview</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <pre className="max-h-48 overflow-auto rounded-lg bg-muted/50 p-4 text-xs leading-relaxed">
                        {result.text_preview}
                      </pre>
                    </CardContent>
                  </Card>
                )}
              </TabsContent>
            </Tabs>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
