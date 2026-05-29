// Go Physics Worker — shared library (.dll / .so) that implements
// the PhysicsWorker contract from the proto file.
//
// C-compatible exports accept / return JSON strings so Python can
// call them via ctypes without needing protobuf bindings.
//
// Build:
//   go build -buildmode=c-shared -o physics.dll  .   # Windows
//   go build -buildmode=c-shared -o libphysics.so .   # Linux/macOS

package main

import (
	"C"
	"encoding/json"
	"math"
	"math/rand"
	"sync"

	"time"
)

// ─── Internal State ─────────────────────────────────────────

type physicsState struct {
	mu             sync.Mutex
	Age            int     `json:"age"`
	Gravity        float64 `json:"gravity"`
	Chaos          float64 `json:"chaos"`
	Stability      float64 `json:"stability"`
	ExpansionRate  float64 `json:"expansion_rate"`
	Complexity     float64 `json:"complexity"`
	Temperature    float64 `json:"temperature"`
	Civilizations  int     `json:"civilizations"`
}

var state = &physicsState{
	Gravity:       0.01,
	Chaos:         0.05,
	Stability:     1.0,
	ExpansionRate: 0.01,
	Complexity:    0.5,
	Temperature:   0.7,
}

// ─── Input/Output structs (mirror the proto messages) ───────

type memorySample struct {
	Task     string            `json:"task"`
	Result   string            `json:"result"`
	Score    float64           `json:"score"`
	Metadata map[string]string `json:"metadata"`
}

type zoneState struct {
	ID                string    `json:"id"`
	Name              string    `json:"name"`
	ZoneType          string    `json:"zone_type"`
	Position          [3]float64 `json:"position"`
	Size              float64   `json:"size"`
	Gravity           float64   `json:"gravity"`
	Chaos             float64   `json:"chaos"`
	Stability         float64   `json:"stability"`
	Population        int       `json:"population"`
	CivilizationLevel int       `json:"civilization_level"`
}

type physicsInput struct {
	Memories          []memorySample `json:"memories"`
	Tick              int64          `json:"tick"`
	Zone              *zoneState     `json:"zone,omitempty"`
	GlobalGravityBase float64        `json:"global_gravity_base"`
	GlobalChaosFactor float64        `json:"global_chaos_factor"`
}

type terrainParams struct {
	Height         float64 `json:"height"`
	Roughness      float64 `json:"roughness"`
	Density        float64 `json:"density"`
	Expansion      float64 `json:"expansion"`
	ColorIntensity float64 `json:"color_intensity"`
}

type cosmicPhenomenon struct {
	Type      string    `json:"type"`
	Intensity float64   `json:"intensity"`
	Position  [3]float64 `json:"position"`
}

type physicsOutput struct {
	Gravity         float64            `json:"gravity"`
	Chaos           float64            `json:"chaos"`
	Stability       float64            `json:"stability"`
	ExpansionRate   float64            `json:"expansion_rate"`
	Complexity      float64            `json:"complexity"`
	Temperature     float64            `json:"temperature"`
	Emotion         string             `json:"emotion"`
	Terrain         terrainParams      `json:"terrain"`
	Phenomena       []cosmicPhenomenon `json:"phenomena"`
	ProcessingTimeMs float64           `json:"processing_time_ms"`
}

// ─── Helper ─────────────────────────────────────────────────

func computeEmotion(g, chaos, stab, expansion, comp float64) string {
	if chaos > 0.7 {
		return "fear"
	}
	if stab > 0.8 {
		return "calm"
	}
	if expansion > 0.05 {
		return "joy"
	}
	if comp > 0.7 {
		return "curiosity"
	}
	return "focus"
}

func clamp(v, lo, hi float64) float64 {
	if v < lo {
		return lo
	}
	if v > hi {
		return hi
	}
	return v
}

// ─── C Exports ──────────────────────────────────────────────

//export ComputePhysics
func ComputePhysics(inputJSON *C.char) *C.char {
	input := C.GoString(inputJSON)

	var in physicsInput
	if err := json.Unmarshal([]byte(input), &in); err != nil {
		return C.CString(`{"error":"` + err.Error() + `"}`)
	}

	start := time.Now()

	state.mu.Lock()
	defer state.mu.Unlock()

	memories := in.Memories
	if len(memories) == 0 {
		state.Age++
		out := buildOutput(start)
		b, _ := json.Marshal(out)
		return C.CString(string(b))
	}

	var successCount, failureCount int
	var totalScore float64
	for _, m := range memories {
		totalScore += m.Score
		if m.Score > 80 {
			successCount++
		} else if m.Score < 40 {
			failureCount++
		}
	}
	total := len(memories)
	successRate := float64(successCount) / float64(total)
	failureRate := float64(failureCount) / float64(total)
	avgScore := totalScore / float64(total)

	baseGravity := in.GlobalGravityBase
	baseChaos := in.GlobalChaosFactor
	if in.Zone != nil {
		baseGravity = in.Zone.Gravity
		baseChaos = in.Zone.Chaos
	}

	state.Gravity = baseGravity + (successRate*0.02 - failureRate*0.03)
	state.Chaos = clamp(baseChaos+(failureRate*0.1-successRate*0.02), 0, 1)
	state.Stability = 1.0 - state.Chaos
	state.ExpansionRate = clamp(0.01+successRate*0.02-failureRate*0.01, 0, 1)
	state.Complexity = clamp(0.3+avgScore/100*0.7, 0, 1)
	state.Temperature = clamp(0.3+avgScore/100*0.7, 0, 1)
	state.Age++

	out := buildOutput(start)
	b, _ := json.Marshal(out)
	return C.CString(string(b))
}

//export GetTerrain
func GetTerrain(outputJSON *C.char) *C.char {
	input := C.GoString(outputJSON)

	var out physicsOutput
	if err := json.Unmarshal([]byte(input), &out); err != nil {
		return C.CString(`{"error":"` + err.Error() + `"}`)
	}

	t := terrainParams{
		Height:         out.Gravity * 100,
		Roughness:      out.Chaos * 5,
		Density:        out.Complexity * 10,
		Expansion:      out.ExpansionRate * 100,
		ColorIntensity: out.Temperature,
	}
	b, _ := json.Marshal(t)
	return C.CString(string(b))
}

//export GetPhenomena
func GetPhenomena(outputJSON *C.char) *C.char {
	input := C.GoString(outputJSON)

	var out physicsOutput
	if err := json.Unmarshal([]byte(input), &out); err != nil {
		return C.CString(`{"error":"` + err.Error() + `"}`)
	}

	var phenomena []cosmicPhenomenon
	rng := rand.New(rand.NewSource(time.Now().UnixNano()))

	if out.Chaos > 0.6 {
		phenomena = append(phenomena, cosmicPhenomenon{
			Type:      "black_hole",
			Intensity: out.Chaos,
			Position:  [3]float64{rng.Float64()*20 - 10, rng.Float64()*20 - 10, rng.Float64()*20 - 10},
		})
	}
	if out.Stability > 0.7 {
		phenomena = append(phenomena, cosmicPhenomenon{
			Type:      "galaxy",
			Intensity: out.Stability,
			Position:  [3]float64{rng.Float64()*20 - 10, rng.Float64()*20 - 10, rng.Float64()*20 - 10},
		})
	}
	if out.Complexity > 0.6 {
		phenomena = append(phenomena, cosmicPhenomenon{
			Type:      "nebula",
			Intensity: out.Complexity,
			Position:  [3]float64{rng.Float64()*20 - 10, rng.Float64()*20 - 10, rng.Float64()*20 - 10},
		})
	}

	b, _ := json.Marshal(phenomena)
	return C.CString(string(b))
}

//export ResetPhysics
func ResetPhysics() {
	state.mu.Lock()
	defer state.mu.Unlock()
	state.Age = 0
	state.Gravity = 0.01
	state.Chaos = 0.05
	state.Stability = 1.0
	state.ExpansionRate = 0.01
	state.Complexity = 0.5
	state.Temperature = 0.7
	state.Civilizations = 0
}

//export GetStateJSON
func GetStateJSON() *C.char {
	state.mu.Lock()
	defer state.mu.Unlock()
	b, _ := json.Marshal(state)
	return C.CString(string(b))
}

// ─── Output builder ─────────────────────────────────────────

func buildOutput(start time.Time) physicsOutput {
	elapsed := float64(time.Since(start).Microseconds()) / 1000.0
	emotion := computeEmotion(state.Gravity, state.Chaos, state.Stability, state.ExpansionRate, state.Complexity)

	return physicsOutput{
		Gravity:         state.Gravity,
		Chaos:           state.Chaos,
		Stability:       state.Stability,
		ExpansionRate:   state.ExpansionRate,
		Complexity:      state.Complexity,
		Temperature:     state.Temperature,
		Emotion:         emotion,
		ProcessingTimeMs: math.Round(elapsed*100) / 100,
		Terrain: terrainParams{
			Height:         state.Gravity * 100,
			Roughness:      state.Chaos * 5,
			Density:        state.Complexity * 10,
			Expansion:      state.ExpansionRate * 100,
			ColorIntensity: state.Temperature,
		},
		Phenomena: nil, // Caller uses GetPhenomena separately
	}
}

// ─── Required for c-shared build mode ───────────────────────

func main() {}
