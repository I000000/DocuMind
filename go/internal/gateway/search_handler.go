package gateway

import (
	"net/http"

	"github.com/gin-gonic/gin"
	"go.uber.org/zap"

	searchv1 "github.com/I000000/DocuMind/gen/documind/search/v1"
	"github.com/I000000/DocuMind/internal/httperr"
)

// SearchHandler — HTTP-хендлеры gateway, вызывающие Search Service по gRPC.
//
// Роуты:
//
//	POST /api/v1/search    → SemanticSearch
//	POST /api/v1/ask       → AskQuestion (RAG)
//	POST /api/v1/summarize → Summarize
type SearchHandler struct {
	client *SearchClient
	logger *zap.Logger
}

func NewSearchHandler(client *SearchClient, logger *zap.Logger) *SearchHandler {
	return &SearchHandler{
		client: client,
		logger: logger.With(zap.String("component", "gateway_search_handler")),
	}
}

// ---------- Request bodies ----------

type semanticSearchRequest struct {
	Query       string   `json:"query" binding:"required"`
	TopK        int32    `json:"top_k"`
	DocumentIDs []string `json:"document_ids"`
}

type askQuestionRequest struct {
	Question    string   `json:"question" binding:"required"`
	TopK        int32    `json:"top_k"`
	DocumentIDs []string `json:"document_ids"`
}

type summarizeRequest struct {
	DocumentID string `json:"document_id" binding:"required"`
	MaxPoints  int32  `json:"max_points"`
}

// ---------- Handlers ----------

// Search — POST /api/v1/search
func (h *SearchHandler) Search(c *gin.Context) {
	var req semanticSearchRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid request: " + err.Error()})
		return
	}

	token := extractBearerToken(c)
	resp, err := h.client.SemanticSearch(
		c.Request.Context(), token, req.Query, req.TopK, req.DocumentIDs,
	)
	if err != nil {
		h.respondGRPCError(c, err)
		return
	}

	results := make([]map[string]any, len(resp.Results))
	for i, r := range resp.Results {
		results[i] = searchResultToJSON(r)
	}

	c.JSON(http.StatusOK, gin.H{
		"results":     results,
		"total_found": resp.TotalFound,
	})
}

// Ask — POST /api/v1/ask
func (h *SearchHandler) Ask(c *gin.Context) {
	var req askQuestionRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid request: " + err.Error()})
		return
	}

	token := extractBearerToken(c)
	resp, err := h.client.AskQuestion(
		c.Request.Context(), token, req.Question, req.TopK, req.DocumentIDs,
	)
	if err != nil {
		h.respondGRPCError(c, err)
		return
	}

	sources := make([]map[string]any, len(resp.Sources))
	for i, s := range resp.Sources {
		sources[i] = sourceToJSON(s)
	}

	c.JSON(http.StatusOK, gin.H{
		"answer":      resp.Answer,
		"sources":     sources,
		"has_answer":  resp.HasAnswer,
		"model":       resp.Model,
		"duration_ms": resp.DurationMs,
	})
}

// Summarize — POST /api/v1/summarize
func (h *SearchHandler) Summarize(c *gin.Context) {
	var req summarizeRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "invalid request: " + err.Error()})
		return
	}

	token := extractBearerToken(c)
	resp, err := h.client.Summarize(
		c.Request.Context(), token, req.DocumentID, req.MaxPoints,
	)
	if err != nil {
		h.respondGRPCError(c, err)
		return
	}

	c.JSON(http.StatusOK, gin.H{
		"summary":     resp.Summary,
		"key_points":  resp.KeyPoints,
		"model":       resp.Model,
		"duration_ms": resp.DurationMs,
	})
}

func (h *SearchHandler) respondGRPCError(c *gin.Context, err error) {
	status, message := httperr.FromGRPC(err)
	h.logger.Warn("grpc_call_failed",
		zap.String("path", c.FullPath()),
		zap.Int("status", status),
		zap.Error(err),
	)
	c.JSON(status, gin.H{"error": message})
}

// ---------- JSON mappers ----------

// searchResultToJSON — явный маппинг proto → JSON (snake_case),
// как documentToJSON в document_handler.go.
func searchResultToJSON(r *searchv1.SearchResult) map[string]any {
	return map[string]any{
		"chunk_id":       r.ChunkId,
		"document_id":    r.DocumentId,
		"document_title": r.DocumentTitle,
		"chunk_index":    r.ChunkIndex,
		"page":           r.Page,
		"content":        r.Content,
		"rerank_score":   r.RerankScore,
		"vec_score":      r.VecScore,
	}
}

func sourceToJSON(s *searchv1.Source) map[string]any {
	return map[string]any{
		"chunk_id":       s.ChunkId,
		"document_id":    s.DocumentId,
		"document_title": s.DocumentTitle,
		"chunk_index":    s.ChunkIndex,
		"page":           s.Page,
		"quote":          s.Quote,
	}
}
