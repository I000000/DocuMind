package gateway

import (
	"context"
	"fmt"

	"go.opentelemetry.io/contrib/instrumentation/google.golang.org/grpc/otelgrpc"
	"go.uber.org/zap"
	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"

	searchv1 "github.com/I000000/DocuMind/gen/documind/search/v1"
)

// SearchClient — gRPC-клиент к Search Service (Python, :50051).
//
// Оборачивает сгенерированный клиент и добавляет:
//   - автопропагацию trace context через otelgrpc stats handler;
//   - передачу JWT-токена клиента в gRPC metadata (на будущее — auth в search_service).
type SearchClient struct {
	conn   *grpc.ClientConn
	client searchv1.SearchServiceClient
	logger *zap.Logger
}

// NewSearchClient создаёт gRPC-клиент к search-service.
// Соединение устанавливается лениво — NewClient не блокируется.
func NewSearchClient(addr string, logger *zap.Logger) (*SearchClient, error) {
	conn, err := grpc.NewClient(addr,
		// В dev используем plaintext. В prod — TLS или mTLS.
		grpc.WithTransportCredentials(insecure.NewCredentials()),
		// otelgrpc stats handler прокидывает traceparent в metadata
		// и создаёт client-span на каждый RPC.
		grpc.WithStatsHandler(otelgrpc.NewClientHandler()),
	)
	if err != nil {
		return nil, fmt.Errorf("dial search-service: %w", err)
	}

	return &SearchClient{
		conn:   conn,
		client: searchv1.NewSearchServiceClient(conn),
		logger: logger.With(zap.String("component", "search_client")),
	}, nil
}

func (c *SearchClient) Close() error {
	return c.conn.Close()
}

// SemanticSearch — векторный поиск + rerank.
func (c *SearchClient) SemanticSearch(
	ctx context.Context,
	token, query string,
	topK int32,
	documentIDs []string,
) (*searchv1.SemanticSearchResponse, error) {
	ctx = withAuthToken(ctx, token)
	return c.client.SemanticSearch(ctx, &searchv1.SemanticSearchRequest{
		Query:       query,
		TopK:        topK,
		DocumentIds: documentIDs,
	})
}

// AskQuestion — RAG: вопрос → ответ с цитатами.
func (c *SearchClient) AskQuestion(
	ctx context.Context,
	token, question string,
	topK int32,
	documentIDs []string,
) (*searchv1.AskQuestionResponse, error) {
	ctx = withAuthToken(ctx, token)
	return c.client.AskQuestion(ctx, &searchv1.AskQuestionRequest{
		Question:    question,
		TopK:        topK,
		DocumentIds: documentIDs,
	})
}

// Summarize — суммаризация документа целиком.
func (c *SearchClient) Summarize(
	ctx context.Context,
	token, documentID string,
	maxPoints int32,
) (*searchv1.SummarizeResponse, error) {
	ctx = withAuthToken(ctx, token)
	return c.client.Summarize(ctx, &searchv1.SummarizeRequest{
		DocumentId: documentID,
		MaxPoints:  maxPoints,
	})
}
