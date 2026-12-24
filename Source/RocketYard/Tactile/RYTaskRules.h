// Rocket Yard - G-120: the rules side of a hands-on game (moved out of UI/TaskScreen/RYTaskGame.h). Plain C++, no engine headers.
//
// The same rules run on the player's machine and on the server, in fixed steps of 1/60 s from the same seed. The player's
// machine sends only what the hand did (FRYTaskInput, stamped with the step it happened in); the server replays it on its
// own copy and alone decides the result. Everything that can change the result belongs in here; meshes, sparks and sounds
// belong to the station.
#pragma once

#include <cmath>
#include <cstdint>
#include <memory>
#include <vector>

/** The games still played on a 2D task screen (the number goes over the network). None: played on the real thing */
enum class ERYTask : uint8_t { None = 0, Dice = 2 };

/** One thing the player's hand did. Id and the meaning of A, B are the game's own; A, B are whole numbers (cm x100 on the real things) */
struct FRYTaskInput
{
	int32_t Step = 0;
	uint8_t Id = 0;
	int16_t A = 0;
	int16_t B = 0;
};

/** Something that happened in the rules: the View reacts with effects, the server's station with sounds for others / items */
struct FRYTaskEvent
{
	int Id = 0;
	double A = 0, B = 0, C = 0;
};

/** Small repeatable random numbers (the same on every machine) */
struct FRYRng
{
	uint32_t S = 0x9E3779B9u;
	void Seed(uint32_t In) { S = In * 2654435761u + 0x9E3779B9u; if (S == 0) { S = 1; } for (int I = 0; I < 4; ++I) { Next(); } }
	uint32_t Next() { S ^= S << 13; S ^= S >> 17; S ^= S << 5; return S; }
	double Unit() { return double(Next() >> 8) / 16777216.0; }          // 0 .. <1 (Math.random())
	double Range(double A, double B) { return A + Unit() * (B - A); }
	int Int(int A, int B) { return A + int(Unit() * double(B - A + 1)); } // A .. B, both included
};

class FRYTaskLogic
{
public:
	static constexpr double Dt = 1.0 / 60.0;
	virtual ~FRYTaskLogic() {}

	/** Params: what the station hands to the game (its own order, see the game's header) */
	void Start(uint32_t Seed, const std::vector<float>& InParams)
	{
		Rng.Seed(Seed);
		Params = InParams;
		StepIndex = 0; Outcome = 0; Grade = 0; FreezeLeft = 0;
		Events.clear();
		OnStart();
	}
	void Step()
	{
		++StepIndex;
		if (FreezeLeft > 0) { --FreezeLeft; return; }
		if (Outcome == 0) { OnStep(); }
	}
	void Input(const FRYTaskInput& In) { if (Outcome == 0) { OnInput(In); } }
	/** Tests: what a good player's hand would do right now (called after every step while the bot plays) */
	virtual void Bot(std::vector<FRYTaskInput>& Out) {}

	bool IsFrozen() const { return FreezeLeft > 0; }
	double Time() const { return StepIndex * Dt; }
	double Param(size_t I, double Default) const { return I < Params.size() ? double(Params[I]) : Default; }

	int StepIndex = 0;
	/** 0 still playing, 1 done well, 2 failed. Once set the rules stop (the player's side plays the ending) */
	int Outcome = 0;
	/** The game's own measure of how well (mistakes made, coins won...) */
	int Grade = 0;
	/** Filled by the rules, emptied by the player's side or the session (server) */
	std::vector<FRYTaskEvent> Events;

protected:
	virtual void OnStart() = 0;
	virtual void OnStep() = 0;
	virtual void OnInput(const FRYTaskInput& In) = 0;
	void Event(int Id, double A = 0, double B = 0, double C = 0) { Events.push_back({Id, A, B, C}); }
	void Finish(int InOutcome, int InGrade) { if (Outcome == 0) { Outcome = InOutcome; Grade = InGrade; } }
	/** Hit-stop: the rules (and with them the picture) hold still for this long, the same on both machines */
	void Freeze(double Seconds) { const int N = int(Seconds / Dt + 0.5); if (N > FreezeLeft) { FreezeLeft = N; } }

	FRYRng Rng;
	std::vector<float> Params;
	int FreezeLeft = 0;
};
