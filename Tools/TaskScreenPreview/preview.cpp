// Rocket Yard - G-22: plays one 2D task screen without Unreal, from a small script, and saves pictures.
//   build.sh <Game>  ->  <out>/<Game>.exe      <Game>.exe script.txt outdir
// Script lines: seed N | param A B C.. | scale S | fps N | wait SEC | move X Y | drag X Y SEC (moves there) | down B | up B | click X Y
//               shot NAME | server A B C.. (station message) | bot (the rules' test player takes over) | result good|bad TEXT | bench N | state
// At the end the sent inputs are replayed on a second Logic (as the server does) and the two results are compared.
#include "UI/TaskScreen/RYTaskGame.h"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <sstream>
#include <thread>

#define RY_CAT2(A, B, C) A##B##C
#define RY_CAT(A, B, C) RY_CAT2(A, B, C)

static uint32_t Crc(const std::vector<uint8_t>& D, size_t From)
{
	static uint32_t T[256];
	if (!T[1]) { for (uint32_t I = 0; I < 256; ++I) { uint32_t C = I; for (int K = 0; K < 8; ++K) { C = C & 1 ? 0xEDB88320u ^ (C >> 1) : C >> 1; } T[I] = C; } }
	uint32_t C = 0xFFFFFFFFu;
	for (size_t I = From; I < D.size(); ++I) { C = T[(C ^ D[I]) & 255] ^ (C >> 8); }
	return C ^ 0xFFFFFFFFu;
}
static void Be(std::vector<uint8_t>& D, uint32_t V) { for (int I = 3; I >= 0; --I) { D.push_back(uint8_t(V >> (8 * I))); } }
static void SavePng(const std::string& File, const FRYBitmap& B)
{
	std::vector<uint8_t> Raw;
	for (int Y = 0; Y < B.H; ++Y)
	{
		Raw.push_back(0);
		for (int X = 0; X < B.W; ++X) { const uint32_t P = B.Px[size_t(Y) * size_t(B.W) + size_t(X)]; Raw.push_back(uint8_t(P >> 16)); Raw.push_back(uint8_t(P >> 8)); Raw.push_back(uint8_t(P)); }
	}
	std::vector<uint8_t> Z = {0x78, 0x01};
	uint32_t S1 = 1, S2 = 0;
	for (const uint8_t V : Raw) { S1 = (S1 + V) % 65521; S2 = (S2 + S1) % 65521; }
	for (size_t I = 0; I < Raw.size(); I += 65535)
	{
		const size_t N = std::min<size_t>(65535, Raw.size() - I);
		Z.push_back(I + N >= Raw.size() ? 1 : 0);
		Z.push_back(uint8_t(N)); Z.push_back(uint8_t(N >> 8)); Z.push_back(uint8_t(~N)); Z.push_back(uint8_t((~N) >> 8));
		Z.insert(Z.end(), Raw.begin() + std::ptrdiff_t(I), Raw.begin() + std::ptrdiff_t(I + N));
	}
	Be(Z, (S2 << 16) | S1);
	std::vector<uint8_t> O = {0x89, 'P', 'N', 'G', 13, 10, 26, 10};
	const auto Chunk = [&](const char* T, const std::vector<uint8_t>& D)
	{
		Be(O, uint32_t(D.size()));
		const size_t From = O.size();
		for (int I = 0; I < 4; ++I) { O.push_back(uint8_t(T[I])); }
		O.insert(O.end(), D.begin(), D.end());
		Be(O, Crc(O, From));
	};
	std::vector<uint8_t> H;
	Be(H, uint32_t(B.W)); Be(H, uint32_t(B.H));
	for (const uint8_t V : {8, 2, 0, 0, 0}) { H.push_back(V); }
	Chunk("IHDR", H); Chunk("IDAT", Z); Chunk("IEND", {});
	std::ofstream F(File, std::ios::binary);
	F.write(reinterpret_cast<const char*>(O.data()), std::streamsize(O.size()));
}

static void Threads(int N, const std::function<void(int)>& Job)
{
	std::vector<std::thread> T;
	for (int I = 1; I < N; ++I) { T.emplace_back(Job, I); }
	Job(0);
	for (std::thread& X : T) { X.join(); }
}

int main(int argc, char** argv)
{
	if (argc < 3) { std::printf("usage: %s script.txt outdir\n", argv[0]); return 2; }
	std::ifstream In(argv[1]);
	const std::string Dir = argv[2];
	uint32_t Seed = 1;
	std::vector<float> Params;
	double Scale = 1.0, Fps = 60.0, X = 400, Y = 330;
	std::unique_ptr<FRYTaskLogic> L;
	std::unique_ptr<FRYTaskView> V;
	const auto Open = [&]()
	{
		if (V) { return; }
		L = RY_CAT(RYMake, RYTEST_GAME, Logic)();
		L->Start(Seed, Params);
		V = RY_CAT(RYMake, RYTEST_GAME, View)(*L);
		V->Tick(0.0);
	};
	int LastOutcome = 0;
	size_t SoundCount = 0;
	const auto Frame = [&](double Dt)
	{
		V->Tick(Dt);
		SoundCount += V->Sounds.size();
		V->Sounds.clear();
		if (L->Outcome != LastOutcome) { LastOutcome = L->Outcome; std::printf("[%.2fs] outcome %d grade %d\n", L->Time(), L->Outcome, L->Grade); }
	};
	const auto Wait = [&](double Sec) { for (int I = 0, N = std::max(1, int(Sec * Fps + 0.5)); I < N; ++I) { Frame(1.0 / Fps); } };
	std::string Row;
	while (std::getline(In, Row))
	{
		std::istringstream S(Row);
		std::string C;
		if (!(S >> C) || C[0] == '/') { continue; }
		if (C == "seed") { S >> Seed; continue; }
		if (C == "param") { float P; while (S >> P) { Params.push_back(P); } continue; }
		if (C == "scale") { S >> Scale; continue; }
		if (C == "fps") { S >> Fps; continue; }
		Open();
		if (C == "wait") { double T = 0; S >> T; Wait(T); }
		else if (C == "move") { S >> X >> Y; V->MouseMove(X, Y); }
		else if (C == "drag")
		{
			double NX = X, NY = Y, T = 0.2;
			S >> NX >> NY >> T;
			const int N = std::max(1, int(T * Fps + 0.5));
			const double OX = X, OY = Y;
			for (int I = 1; I <= N; ++I) { X = OX + (NX - OX) * I / N; Y = OY + (NY - OY) * I / N; V->MouseMove(X, Y); Frame(1.0 / Fps); }
		}
		else if (C == "down" || C == "up") { int B = 0; S >> B; if (C == "down") { V->MouseDown(B); } else { V->MouseUp(B); } }
		else if (C == "click") { S >> X >> Y; V->MouseMove(X, Y); Frame(1.0 / Fps); V->MouseDown(0); Wait(0.05); V->MouseUp(0); }
		else if (C == "bot") { V->bBot = true; }
		else if (C == "server") { std::vector<int32_t> D; int32_t I; while (S >> I) { D.push_back(I); } V->OnServer(D); }
		else if (C == "result") { std::string G, T; S >> G; std::getline(S, T); V->ServerResult(G == "good", std::wstring(T.begin(), T.end())); }
		else if (C == "state") { std::printf("[%.2fs] step %d outcome %d grade %d inputs %d sounds %d\n", L->Time(), L->StepIndex, L->Outcome, L->Grade, int(V->Outbox.size()), int(SoundCount)); }
		else if (C == "shot")
		{
			std::string N;
			S >> N;
			FRYCanvas G(800, 560, Scale);
			V->Draw(G);
			FRYBitmap B;
			G.Render(B, nullptr, 1, 0xFF303840u);
			SavePng(Dir + "/" + N + ".png", B);
			std::printf("[%.2fs] shot %s (%d shapes)\n", L->Time(), N.c_str(), G.NumOps());
		}
		else if (C == "bench")
		{
			int N = 60;
			S >> N;
			double Rec = 0, One = 0, Four = 0;
			FRYCanvas G;
			FRYBitmap B;
			for (int I = 0; I < N; ++I)
			{
				Frame(1.0 / Fps);
				const auto A = std::chrono::steady_clock::now();
				G.Begin(800, 560, 1.5);
				V->Draw(G);
				const auto D = std::chrono::steady_clock::now();
				G.Render(B, nullptr, 1, 0);
				const auto E = std::chrono::steady_clock::now();
				G.Render(B, Threads, 4, 0);
				const auto F = std::chrono::steady_clock::now();
				const auto Ms = [](auto P, auto Q) { return std::chrono::duration<double, std::milli>(Q - P).count(); };
				if (I > 0) { Rec += Ms(A, D); One += Ms(D, E); Four += Ms(E, F); }
			}
			std::printf("bench at 1200x840: draw calls %.2f ms, paint 1 thread %.2f ms, 4 threads %.2f ms, %d shapes\n", Rec / (N - 1), One / (N - 1), Four / (N - 1), G.NumOps());
		}
		else { std::printf("unknown: %s\n", C.c_str()); }
	}
	if (!V) { return 1; }
	// the server's side: the same inputs, its own rules
	std::unique_ptr<FRYTaskLogic> Srv = RY_CAT(RYMake, RYTEST_GAME, Logic)();
	Srv->Start(Seed, Params);
	for (const FRYTaskInput& I : V->Outbox) { while (Srv->StepIndex < I.Step) { Srv->Step(); } Srv->Input(I); }
	while (Srv->StepIndex < L->StepIndex) { Srv->Step(); }
	const bool bSame = Srv->Outcome == L->Outcome && Srv->Grade == L->Grade;
	std::printf("inputs sent %d in %.1f s; client %d/%d, server %d/%d: %s\n", int(V->Outbox.size()), L->Time(), L->Outcome, L->Grade, Srv->Outcome, Srv->Grade, bSame ? "SAME" : "DIFFERENT");
	return bSame ? 0 : 3;
}
