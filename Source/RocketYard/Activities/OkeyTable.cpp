#include "Activities/OkeyTable.h"

#include "Animation/AnimSequence.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/RYFirstPersonHands.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "TimerManager.h"

// Beside the card table, room for a walk between the two
const FVector AOkeyTable::YardSpot(1900.f, 160.f, 1.6f);

namespace RYOkeyTable
{
	constexpr float Top = 58.f;             // the cloth of SM_Yard_Table
	constexpr float TileLong = 4.f;         // SM_OkeyTile, the foot of its picture is at -X
	constexpr float TileWide = 2.95f;       // from one tile to the next
	constexpr float TileThick = 1.1f;
	constexpr float RackX = -41.f;          // the middle of a rack, from its player's side
	constexpr float SlotWide = 3.f;
	// SM_Okey_Rack: how a tile leans on it, the lower edges of the tiles' backs on the front and the back step
	const FVector RackUp(0.6428f, 0.f, 0.7660f);
	const FVector RackFace(-0.7660f, 0.f, 0.6428f);
	const FVector RackEdge[2] = { FVector(-3.6f, 0.f, 1.f), FVector(0.9f, 0.f, 4.f) };

	// The place in front of a player for his groups: four of these lie round the middle like the sails of a windmill
	const FBox2D AreaOfSeat(FVector2D(-35.f, -34.5f), FVector2D(-12.f, 11.5f));
	constexpr float MiddleHalf = 11.5f;
	constexpr float RowStep = 4.25f;
	constexpr float MeldGap = 1.f;
	constexpr int32 StockHigh = 5;
	constexpr int32 StockWide = 8;
	constexpr float StockFar = 8.6f;        // the first row of stacks
	const FVector2D IndicatorSpot(-6.6f, 0.f);
	const FVector2D FinishSpot(-6.6f, 5.f);
	// Thrown away: beside the rack, every tile on top of the one before. A pile grows this high; after that its oldest tiles sink into the lowest one.
	const FVector2D ThrownPile(-41.5f, 27.6f);
	constexpr int32 ThrownHigh = 12;

	constexpr double GatherTime = 0.4;
	constexpr double ShuffleTime = 1.7;
	constexpr double DealGap = 0.018;
	constexpr double DealFly = 0.35;

	FRYOkeyPoints PointsOf(int32 Win, int32 DoubleWin, int32 Shown, int32 Sum, int32 Pairs, int32 Penalty)
	{
		FRYOkeyPoints P;
		P.Win = Win;
		P.DoubleWin = DoubleWin;
		P.ShownIndicator = Shown;
		P.OpenSum = Sum;
		P.OpenPairs = Pairs;
		P.Penalty = Penalty;
		return P;
	}

	const TCHAR* WhyNot(ERYOkeyNo Reason)
	{
		switch (Reason)
		{
		case ERYOkeyNo::DrawFirst:    return TEXT("Önce taş çek.");
		case ERYOkeyNo::AlreadyDrawn: return TEXT("Taşını çektin, şimdi bir taş at.");
		case ERYOkeyNo::NotAGroup:    return TEXT("Bu taşlar seri ya da çift değil.");
		case ERYOkeyNo::TooLittle:    return TEXT("El açmak için 101 ya da 5 çift gerekiyor.");
		case ERYOkeyNo::UseTaken:     return TEXT("Soldan aldığın taşı kullan ya da yerine bırak.");
		case ERYOkeyNo::KeepOne:      return TEXT("Atmak için bir taş kalmalı.");
		case ERYOkeyNo::OpenFirst:    return TEXT("Önce elini açmalısın.");
		case ERYOkeyNo::DoesNotFit:   return TEXT("Taş oraya uymuyor.");
		case ERYOkeyNo::NotFinished:  return TEXT("Elin bitmiyor: kalan 14 taş per olmalı.");
		default:                      return nullptr; // too late or nothing there: he sees that himself
		}
	}
}

AOkeyTable::AOkeyTable()
{
	SeatPose = ERYSeatPose::Okey;
	SitWords = TEXT("Okey Masasına Otur");
	TurnSeconds = 40.f;
	// From the foot of the own rack to the top of the pile across the table: with two players that is the one he takes from
	SeatEye = FVector(2.f, 0.f, 126.f);
	SeatViewPitch = -48.7f;
	SeatFov = 76.f;
	CreateTable(TEXT("/Game/Art/Props/YardTables/MI_Yard_Cloth_Red.MI_Yard_Cloth_Red"));

	UStaticMesh* RackMesh = LoadQuiet<UStaticMesh>(TEXT("/Game/Art/Props/Okey/SM_Okey_Rack.SM_Okey_Rack"));
	for (int32 i = 0; i < NumSeats; ++i)
	{
		const FTransform Frame = SeatFrame(i);
		UStaticMeshComponent* Mesh = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Rack%d"), i));
		Mesh->SetupAttachment(RootComponent);
		Mesh->SetStaticMesh(RackMesh);
		Mesh->SetRelativeLocationAndRotation(Frame.TransformPosition(FVector(RYOkeyTable::RackX, 0.f, RYOkeyTable::Top)), Frame.GetRotation());
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCanEverAffectNavigation(false);
		Mesh->SetCullDistance(2500.f);
		Racks.Add(Mesh);
	}

	TileMesh = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Tiles"));
	TileMesh->SetupAttachment(RootComponent);
	TileMesh->SetStaticMesh(LoadQuiet<UStaticMesh>(TEXT("/Game/Art/Props/Okey/SM_OkeyTile.SM_OkeyTile")));
	TileMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	TileMesh->SetCanEverAffectNavigation(false);
	TileMesh->SetNumCustomDataFloats(3); // the face, the shine, how much of its own light the face has
	TileMesh->SetCullDistances(1500, 2000);
	TileMesh->bDisableCollision = true;

	AddSound(TileSounds, TEXT("/Game/Audio/Okey/SFX_Okey_Tile_01.SFX_Okey_Tile_01"));
	AddSound(TileSounds, TEXT("/Game/Audio/Okey/SFX_Okey_Tile_02.SFX_Okey_Tile_02"));
	AddSound(TileSounds, TEXT("/Game/Audio/Okey/SFX_Okey_Tile_03.SFX_Okey_Tile_03"));
	AddSound(DrawSounds, TEXT("/Game/Audio/Okey/SFX_Okey_Draw_01.SFX_Okey_Draw_01"));
	AddSound(DrawSounds, TEXT("/Game/Audio/Okey/SFX_Okey_Draw_02.SFX_Okey_Draw_02"));
	ShuffleSound = LoadQuiet<USoundBase>(TEXT("/Game/Audio/Okey/SFX_Okey_Shuffle.SFX_Okey_Shuffle"));
	OpenSound = LoadQuiet<USoundBase>(TEXT("/Game/Audio/Okey/SFX_Okey_Open.SFX_Okey_Open"));
	WinSound = LoadQuiet<USoundBase>(TEXT("/Game/Audio/Okey/SFX_Okey_Win.SFX_Okey_Win"));
	PlayAnim = LoadQuiet<UAnimSequence>(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Sit_Okey_Play.Anim_Prisoner_V3_Sit_Okey_Play"));
	for (uint8& Slot : Rack)
	{
		Slot = RYOkey::Closed;
	}
}

void AOkeyTable::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AOkeyTable, Shown);
}

void AOkeyTable::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority())
	{
		ClearTotals();
	}
	MakeTiles();
}

void AOkeyTable::MakeTiles()
{
	Tiles.SetNum(RYOkey::NumTiles);
	TArray<FTransform> Start;
	Start.Init(FTransform::Identity, RYOkey::NumTiles);
	TileMesh->ClearInstances();
	TileMesh->AddInstances(Start, false);
	Settle(false, true);
	Seen = Shown;
	bSeenAny = true;
}

// ---------------------------------------------------------------------------------------------------------------------
// Server

void AOkeyTable::ClearTotals()
{
	Counts.Reset();
	HandsPlayed = 0;
	Shown.bCountOver = false;
	Shown.Hands = Shown.Champion = 0;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		Shown.Total[i] = static_cast<int16>(Sitters[i] ? TotalOnJoining(i) : FirstTotal());
	}
}

void AOkeyTable::SeatTaken(int32 Seat)
{
	// G-153: the others keep what they have, and he has what he had when he got up
	Shown.Total[Seat] = static_cast<int16>(TotalOnJoining(Seat));
	Shown.Hands = static_cast<uint8>(HandsPlayed); // nobody of the old match is left: a new one
	if (IsInHand(Seat))
	{
		// He is back in the same hand: his tiles, and the whole time if it is his turn
		Publish(false);
		if (Shown.Turn == Seat)
		{
			StartClock(FMath::Max(0.f, Shown.ReadyAt - ServerNow()));
		}
	}
	else if (Shown.Phase == EOkeyPhase::Result)
	{
		Shown.Joined |= 1 << Seat;
	}
}

void AOkeyTable::SeatLeft(int32 Seat, const FString& Name)
{
	Shown.Total[Seat] = static_cast<int16>(FirstTotal());
	if (IsInHand(Seat))
	{
		int32 Left = 0;
		for (const int32 Other : Order)
		{
			Left += Sitters[Other] != nullptr;
		}
		if (Left >= 2)
		{
			TellAll(FString::Printf(TEXT("%s masadan kalktı, elini masa oynuyor."), *Name));
			if (Shown.Turn == Seat)
			{
				StartClock(FMath::Max(0.f, Shown.ReadyAt - ServerNow())); // the tiles may still be on their way
			}
		}
		else
		{
			TellAll(FString::Printf(TEXT("%s masadan kalktı, el puansız bitti."), *Name));
			EndHand();
		}
	}
	else if (Shown.Phase == EOkeyPhase::Result && NumSeated() == 0)
	{
		EndHand(); // nobody reads it any more
	}
}

void AOkeyTable::ChangeGameKind(int32 Kind)
{
	Shown.bHundred = Kind == 1;
	ClearTotals();
	EndHand();
}

FString AOkeyTable::ChampionNames(int32 Me) const
{
	TArray<FString> Names;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (Shown.Champion & (1 << i))
		{
			Names.Add(HasPlayed(i) ? NameFor(i, Me) : FString(TEXT("Kalkan oyuncu")));
		}
	}
	return FString::Join(Names, TEXT(" ve "));
}

void AOkeyTable::TactileServerChoice(APC_PrisonerController* PC, int32 Choice)
{
	// Who, how far and how often: checked by the tactile component before this. Whether it is his turn, whether he holds that tile and whether
	// the move is possible: the rules decide, with the server's own tiles.
	const int32 Seat = SeatOfPlayer(PC);
	if (Seat == INDEX_NONE || ServerNow() < Shown.ReadyAt - 0.1f)
	{
		return;
	}
	if (Shown.Phase != EOkeyPhase::Play)
	{
		// Whoever sits here may deal; another game takes everybody's count away, so the others are asked (G-153)
		if (Choice != DealChoice)
		{
			HandleAsk(Seat, Choice);
		}
		else if (!Ask.IsOpen())
		{
			Deal(Seat);
		}
		return;
	}
	const int32 Player = PlayerOfSeat(Seat);
	if (Player == INDEX_NONE)
	{
		return;
	}
	if (Choice == DrawChoice)
	{
		Moved(Seat, EOkeyMove::Draw, RYOkey::Closed, Rules.DrawStock(Player));
	}
	else if (Choice == TakeChoice)
	{
		const ERYOkeyNo Result = Rules.TakeLeft(Player);
		Moved(Seat, EOkeyMove::Take, RYOkey::Closed, Result);
	}
	else if (Choice == GiveBackChoice)
	{
		const ERYOkeyNo Result = Rules.GiveBack(Player);
		if (Result == ERYOkeyNo::UseTaken)
		{
			Tell(Seat, TEXT("Taş indirdin, aldığın taşı artık geri bırakamazsın."));
			return;
		}
		Moved(Seat, EOkeyMove::GiveBack, RYOkey::Closed, Result);
	}
	else if (Choice >= DiscardChoice && Choice < DiscardChoice + RYOkey::NumTiles)
	{
		const uint8 Tile = static_cast<uint8>(Choice - DiscardChoice);
		Moved(Seat, EOkeyMove::Discard, Tile, Rules.Discard(Player, Tile));
	}
	else if (Choice >= FinishChoice && Choice < FinishChoice + RYOkey::NumTiles)
	{
		const uint8 Tile = static_cast<uint8>(Choice - FinishChoice);
		Moved(Seat, EOkeyMove::Finish, Tile, Rules.Finish(Player, Tile));
	}
	else if (Choice >= AddChoice && Choice < AddChoice + 200 * RYOkey::NumTiles)
	{
		const int32 Tile = (Choice - AddChoice) % 200;
		if (Tile < RYOkey::NumTiles)
		{
			Moved(Seat, EOkeyMove::Add, static_cast<uint8>(Tile), Rules.AddTo(Player, (Choice - AddChoice) / 200, static_cast<uint8>(Tile)));
		}
	}
}

void AOkeyTable::TactileServerLayout(APC_PrisonerController* PC, const TArray<uint8>& Layout)
{
	// Checked as above; the numbers in here are a client's: only as many groups and tiles as a hand can have get any further
	const int32 Seat = SeatOfPlayer(PC);
	const int32 Player = Seat != INDEX_NONE ? PlayerOfSeat(Seat) : INDEX_NONE;
	if (Player == INDEX_NONE || Shown.Phase != EOkeyPhase::Play || !Shown.bHundred || ServerNow() < Shown.ReadyAt - 0.1f)
	{
		return;
	}
	TArray<FRYOkeyGame::FGroup> Groups;
	for (int32 i = 0; i < Layout.Num();)
	{
		const int32 Num = Layout[i++];
		if (Num < 2 || Num > 13 || i + Num > Layout.Num() || Groups.Num() >= 11)
		{
			return;
		}
		Groups.AddDefaulted_GetRef().Append(&Layout[i], Num);
		i += Num;
	}
	if (Groups.Num() > 0)
	{
		Moved(Seat, EOkeyMove::Open, RYOkey::Closed, Rules.Open(Player, Groups));
	}
}

bool AOkeyTable::Deal(int32 Seat)
{
	VacateLost();
	TArray<int32> Now;
	uint8 Mask = 0;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (Sitters[i])
		{
			Now.Add(i);
			Mask |= 1 << i;
		}
	}
	if (Now.Num() < 2)
	{
		return false;
	}
	// The dealer goes round with every hand; whoever sits to his right begins
	int32 Dealer = Now.IndexOfByKey(Seat);
	if (Shown.Phase == EOkeyPhase::Result && Shown.Seats == Mask && Now.Contains(Shown.Dealer))
	{
		Dealer = (Now.IndexOfByKey(static_cast<int32>(Shown.Dealer)) + 1) % Now.Num();
	}
	const FRYOkeyPoints Worth = RYOkeyTable::PointsOf(WinPoints, DoubleWinPoints, IndicatorPoints, OpenSum, OpenPairs, PenaltyPoints);
	Rules = FRYOkeyGame();
	if (!Rules.Start(Shown.bHundred ? ERYOkeyMode::Hundred : ERYOkeyMode::Plain, Now.Num(), (Dealer + 1) % Now.Num(), &ASeatedGameTable::RandomBits, Worth))
	{
		return false;
	}
	if (Shown.bCountOver)
	{
		ClearTotals();
	}
	Order = Now;
	Shown.Joined = 0;
	Shown.Phase = EOkeyPhase::Play;
	Shown.Seats = Mask;
	Shown.Dealer = static_cast<uint8>(Now[Dealer]);
	++Shown.Game;
	Shown.MoveKind = EOkeyMove::None;
	Shown.MoveTile = RYOkey::Closed;
	for (int16& Sum : Shown.Points)
	{
		Sum = 0;
	}
	Publish(true);
	if (!Shown.bHundred && Rules.GetIndicatorHolder() >= 0)
	{
		TellAll(FString::Printf(TEXT("Gösterge %s oyuncusunda çıktı: herkesten %d puan."), *SitterName(Sitters[Order[Rules.GetIndicatorHolder()]]), IndicatorPoints));
	}
	return true;
}

void AOkeyTable::Moved(int32 Seat, EOkeyMove Kind, uint8 Tile, ERYOkeyNo Result, bool bByServer)
{
	if (Result != ERYOkeyNo::Yes)
	{
		if (const TCHAR* Words = RYOkeyTable::WhyNot(Result))
		{
			Tell(Seat, Words);
		}
		return;
	}
	const bool bIsBack = bAway[Seat] && !bByServer;
	MarkMove(Seat, bByServer);
	const uint8 Before = Shown.Turn;
	const int32 Player = PlayerOfSeat(Seat);
	const int32 Penalty = Shown.Penalty[Seat];
	++Shown.Move;
	Shown.MoveKind = Kind;
	Shown.MoveSeat = static_cast<uint8>(Seat);
	Shown.MoveTile = Tile;
	if (Rules.IsOver())
	{
		FinishHand();
	}
	const bool bOkey = Tile != RYOkey::Closed && RYOkey::IsOkey(Tile, Rules.GetIndicator());
	const bool bNewTurn = Rules.IsOver() || Order[Rules.GetTurn()] != Before;
	if (bIsBack && !bNewTurn)
	{
		StartClock(0.f); // his turn began with the short time of somebody who is away
	}
	Publish(bNewTurn);
	if (Shown.bHundred && Kind == EOkeyMove::Discard && Rules.GetPenalty(Player) > Penalty)
	{
		TellAll(FString::Printf(TEXT("%s %s attı: %d ceza."), *NameFor(Seat, INDEX_NONE), bOkey ? TEXT("okey") : TEXT("işlek taş"), Rules.GetPenalty(Player) - Penalty));
	}
}

void AOkeyTable::FinishHand()
{
	Shown.Phase = EOkeyPhase::Result;
	Shown.Joined = 0;
	Shown.Hands = static_cast<uint8>(++HandsPlayed);
	Shown.bCountOver = Shown.bHundred && HandsPlayed >= HundredHands;
	for (int32 p = 0; p < Order.Num(); ++p)
	{
		const int32 At = Order[p];
		Shown.Points[At] = static_cast<int16>(Rules.GetPoints(p));
		if (Sitters[At])
		{
			Shown.Total[At] = static_cast<int16>(AddToCount(At, Shown.Points[At]));
			Shown.bCountOver |= !Shown.bHundred && Shown.Total[At] <= 0;
		}
	}
	if (!Shown.bCountOver)
	{
		return;
	}
	// The most points that are left, in 101 the fewest that were collected; two with the same number share it
	const int32 Sign = Shown.bHundred ? -1 : 1;
	int32 Best = MIN_int32;
	for (const int32 At : Order)
	{
		const int32 Worth = Sitters[At] ? Sign * Shown.Total[At] : MIN_int32;
		Shown.Champion = static_cast<uint8>(Worth > Best ? 1 << At : Worth == Best && Worth > MIN_int32 ? Shown.Champion | 1 << At : Shown.Champion);
		Best = FMath::Max(Best, Worth);
	}
	if (Shown.Champion != 0)
	{
		Announce(FString::Printf(TEXT("%s: %s maçı kazandı, %d puan."), GameKindName(GetGameKind()), *ChampionNames(INDEX_NONE), Sign * Best), 0.6f);
	}
}

void AOkeyTable::OnTurnTimeout()
{
	// Nobody can hold the table up: the server plays for whoever does not
	VacateLost();
	const int32 Seat = Shown.Turn;
	const int32 Player = PlayerOfSeat(Seat);
	if (Shown.Phase != EOkeyPhase::Play || Player == INDEX_NONE)
	{
		return;
	}
	if (Rules.GetTaken() != RYOkey::Closed)
	{
		// Once he has laid something down it cannot go back: then it is laid down as well
		if (Rules.GiveBack(Player) == ERYOkeyNo::Yes)
		{
			Moved(Seat, EOkeyMove::GiveBack, RYOkey::Closed, ERYOkeyNo::Yes, true);
		}
		else if (Rules.UseTaken(Player))
		{
			Moved(Seat, EOkeyMove::Open, RYOkey::Closed, ERYOkeyNo::Yes, true);
		}
	}
	if (Rules.MustDraw())
	{
		Moved(Seat, EOkeyMove::Draw, RYOkey::Closed, Rules.DrawStock(Player), true);
	}
	const uint8 Tile = Rules.PickDiscard(Player);
	Moved(Seat, EOkeyMove::Discard, Tile, Rules.Discard(Player, Tile), true);
	CountAutoMove(Seat); // last: it may take him off his stool, and end the hand with him
}

void AOkeyTable::EndHand()
{
	if (Shown.bCountOver)
	{
		ClearTotals();
	}
	Shown.Joined = 0;
	Rules = FRYOkeyGame();
	Order.Reset();
	Shown.Phase = EOkeyPhase::Open;
	Shown.Seats = 0;
	Shown.MoveKind = EOkeyMove::None;
	Shown.MoveTile = RYOkey::Closed;
	for (int16& Sum : Shown.Points)
	{
		Sum = 0;
	}
	Publish(true);
}

void AOkeyTable::Publish(bool bNewTurn)
{
	const bool bHand = Rules.GetPlayers() > 0;
	const bool bWon = bHand && Rules.IsOver() && Rules.GetWinner() >= 0;
	Shown.Stock = static_cast<uint8>(bHand ? Rules.GetStock() : 0);
	Shown.Indicator = bHand ? Rules.GetIndicator() : RYOkey::Closed;
	Shown.Turn = static_cast<uint8>(bHand ? Order[Rules.GetTurn()] : 0);
	Shown.bMustDraw = bHand && Rules.MustDraw();
	Shown.Taken = bHand ? Rules.GetTaken() : RYOkey::Closed;
	Shown.Winner = static_cast<uint8>(bWon ? Order[Rules.GetWinner()] : 255);
	Shown.bDouble = bWon && Rules.IsDoubleFinish();
	Shown.Opened = Shown.Pairs = 0;
	Shown.Melds.Reset();
	for (int32 i = 0; i < NumSeats; ++i)
	{
		const int32 Player = PlayerOfSeat(i);
		TArray<uint8> Hand;
		Shown.Thrown[i].Tiles.Reset();
		Shown.Penalty[i] = 0;
		if (Player != INDEX_NONE)
		{
			// Plain okey: the winner's tiles lie open on the table
			if (Shown.bHundred || !bWon || Player != Rules.GetWinner())
			{
				Hand = Rules.GetHand(Player);
			}
			Shown.Thrown[i].Tiles = Rules.GetDiscards(Player);
			Shown.Penalty[i] = static_cast<int16>(Shown.bHundred ? Rules.GetPenalty(Player) : 0);
			Shown.Opened |= Rules.HasOpened(Player) ? 1 << i : 0;
			Shown.Pairs |= Rules.OpenedWithPairs(Player) ? 1 << i : 0;
		}
		Shown.InHand[i] = static_cast<uint8>(Hand.Num());
		SendPrivate(i, Hand);
	}
	for (const FRYOkeyMeld& Meld : Rules.GetMelds())
	{
		FOkeyMeldShown& Out = Shown.Melds.AddDefaulted_GetRef();
		Out.Owner = static_cast<uint8>(Order[Meld.Owner]);
		Out.bPair = Meld.bPair;
		Out.Tiles = Meld.Tiles;
	}
	for (const FRYOkeyGame::FGroup& Group : Rules.GetWinningGroups())
	{
		FOkeyMeldShown& Out = Shown.Melds.AddDefaulted_GetRef();
		Out.Owner = Shown.Winner;
		Out.Tiles = Group;
	}

	const bool bDealt = Shown.Phase == EOkeyPhase::Play && Seen.Game != Shown.Game;
	OnRep_Shown();
	if (bNewTurn)
	{
		using namespace RYOkeyTable;
		StartClock(bDealt ? static_cast<float>(GatherTime + ShuffleTime + DealFly + DealGap * (Order.Num() * (Shown.bHundred ? 21 : 14) + 1))
			: Shown.Phase == EOkeyPhase::Result ? ResultSeconds : 0.f);
	}
	ForceNetUpdate();
}

void AOkeyTable::StartClock(float Busy)
{
	GetWorldTimerManager().ClearTimer(TurnTimer);
	Shown.ReadyAt = ServerNow() + Busy;
	Shown.TurnEnd = Shown.TurnWhole = 0.f;
	if (Shown.Phase == EOkeyPhase::Play)
	{
		Shown.TurnWhole = TurnTimeOf(Shown.Turn, Shown.bHundred ? HundredTurnSeconds : TurnSeconds);
		Shown.TurnEnd = Shown.ReadyAt + Shown.TurnWhole;
		GetWorldTimerManager().SetTimer(TurnTimer, this, &AOkeyTable::OnTurnTimeout, Busy + Shown.TurnWhole + 0.4f, false);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Every machine: from one state to the next

void AOkeyTable::OnRep_Shown()
{
	if (Tiles.Num() != RYOkey::NumTiles || !bSeenAny)
	{
		return; // BeginPlay lays the tiles out
	}
	using namespace RYOkeyTable;
	const double Now = GetWorld()->GetTimeSeconds();
	const bool bNewHand = Shown.Game != Seen.Game && Shown.Phase == EOkeyPhase::Play;
	if (bNewHand)
	{
		// Everything goes into the middle and is stirred; then the state is dealt out
		ShuffleStart = Now + GatherTime;
		DealAt = ShuffleStart + ShuffleTime;
		PlaySoundAt(ShuffleSound, FVector(0.f, 0.f, Top + 2.f), 0.9f);
		SyncRack();
		ReadRack(); // the hand may have come before the new okey
		Settle(false, false);
	}
	else
	{
		if (Shown.Phase != EOkeyPhase::Play)
		{
			DealAt = 0.0;
		}
		if (Shown.Move != Seen.Move && Shown.MoveKind != EOkeyMove::None)
		{
			const int32 Who = Shown.MoveSeat & 3;
			const FVector Spot = SeatFrame(Who).TransformPosition(FVector(-28.f, 0.f, Top + 2.f));
			const bool bWon = Shown.Phase == EOkeyPhase::Result && (Shown.Winner != 255 || Shown.bCountOver);
			const bool bLoud = Shown.MoveKind == EOkeyMove::Open || bWon;
			PlaySoundAt(bWon ? WinSound.Get() : Shown.MoveKind == EOkeyMove::Open ? OpenSound.Get()
				: Shown.MoveKind == EOkeyMove::Draw || Shown.MoveKind == EOkeyMove::Take ? OneOf(DrawSounds) : OneOf(TileSounds), Spot, bLoud ? 0.95f : 0.7f);
			if (Who == LocalSeat && LocalPlayer())
			{
				if (URYFirstPersonHands* Hands = LocalPlayer()->GetFirstPersonHands())
				{
					Hands->PlayGesture(ERYHandGesture::Push, GetActorTransform().TransformPosition(Spot));
				}
			}
			else
			{
				PlayClip(Sitters[Who], PlayAnim);
			}
		}
		SyncRack();
		Settle(false, false);
	}
	Seen = Shown;
	SettledAt = Now + 1.5;
	WakeUp();
}

void AOkeyTable::WantedTiles(TArray<FWant>& Out) const
{
	Out.Reset(RYOkey::NumTiles);
	bool bKnown[RYOkey::NumTiles] = {};
	const auto Add = [&Out, &bKnown](EZone Zone, int32 Whose, int32 Place, uint8 Id)
	{
		// The hand and the table arrive one after the other: no tile is ever in two places
		if (Out.Num() >= RYOkey::NumTiles || (Id < RYOkey::NumTiles && bKnown[Id]))
		{
			return;
		}
		if (Id < RYOkey::NumTiles)
		{
			bKnown[Id] = true;
		}
		Out.Add({ Zone, static_cast<uint8>(Whose), static_cast<uint8>(Place), Id });
	};
	if (Shown.Phase != EOkeyPhase::Open && DealAt <= 0.0)
	{
		Add(EZone::Middle, 0, 0, Shown.Indicator);
		if (Shown.MoveKind == EOkeyMove::Finish)
		{
			Add(EZone::Middle, 0, 1, Shown.MoveTile); // the rules count it to his thrown ones
		}
		for (int32 m = 0; m < Shown.Melds.Num(); ++m)
		{
			for (int32 i = 0; i < Shown.Melds[m].Tiles.Num(); ++i)
			{
				Add(EZone::Meld, m, i, Shown.Melds[m].Tiles[i]);
			}
		}
		for (int32 s = 0; s < NumSeats; ++s)
		{
			for (int32 i = 0; i < Shown.Thrown[s].Tiles.Num(); ++i)
			{
				Add(EZone::Thrown, s, i, Shown.Thrown[s].Tiles[i]);
			}
		}
		for (int32 s = 0; s < NumSeats; ++s)
		{
			if (s == LocalSeat)
			{
				for (int32 i = 0; i < NumSlots; ++i)
				{
					if (Rack[i] != RYOkey::Closed)
					{
						Add(EZone::Rack, s, i, Rack[i]);
					}
				}
				continue;
			}
			for (int32 i = 0; i < Shown.InHand[s]; ++i)
			{
				// Two rows from the middle on; how he really arranged them nobody knows
				const int32 InRow = FMath::Max(11, (Shown.InHand[s] + 1) / 2);
				Add(EZone::Rack, s, (i < InRow ? RowSlots : 0) + (RowSlots - InRow) / 2 + i % InRow, RYOkey::Closed);
			}
		}
	}
	for (int32 i = 0; Out.Num() < RYOkey::NumTiles; ++i)
	{
		Add(EZone::Stock, 0, i, RYOkey::Closed);
	}
}

void AOkeyTable::Settle(bool bDealing, bool bAtOnce)
{
	if (Tiles.Num() != RYOkey::NumTiles)
	{
		return; // before BeginPlay
	}
	LayOutMelds();
	TArray<FWant> Wants;
	WantedTiles(Wants);
	TArray<int32> From;
	From.Init(INDEX_NONE, Wants.Num());
	TArray<bool> bUsed;
	bUsed.Init(false, Tiles.Num());
	const auto Match = [&](TFunctionRef<bool(const FWant&, const FTile&)> Same)
	{
		for (int32 w = 0; w < Wants.Num(); ++w)
		{
			for (int32 t = 0; From[w] == INDEX_NONE && t < Tiles.Num(); ++t)
			{
				if (!bUsed[t] && Same(Wants[w], Tiles[t]))
				{
					From[w] = t;
					bUsed[t] = true;
				}
			}
		}
	};
	Match([](const FWant& W, const FTile& T) { return W.Id == T.Id && W.Zone == T.Zone && W.Whose == T.Whose && W.Place == T.Place; });
	Match([](const FWant& W, const FTile& T) { return W.Id == T.Id && W.Id != RYOkey::Closed; });
	for (int32 w = 0; w < Wants.Num(); ++w)
	{
		if (From[w] != INDEX_NONE)
		{
			continue;
		}
		// Any tile nobody knows will do: the one that would really have been moved, if there is one
		const FWant& W = Wants[w];
		float BestCost = TNumericLimits<float>::Max();
		for (int32 t = 0; t < Tiles.Num(); ++t)
		{
			if (bUsed[t])
			{
				continue;
			}
			const FTile& T = Tiles[t];
			float Cost = 4.f;
			if (T.Zone == W.Zone && T.Whose == W.Whose)
			{
				Cost = 0.01f * FMath::Abs(T.Place - W.Place);
			}
			else if (T.Zone == EZone::Stock)
			{
				Cost = (W.Zone == EZone::Rack ? 1.f : 2.f) - 0.001f * T.Place; // from the top
			}
			else if (T.Zone == EZone::Rack && T.Whose == Shown.MoveSeat)
			{
				Cost = 1.f;
			}
			if (Cost < BestCost)
			{
				BestCost = Cost;
				From[w] = t;
			}
		}
		bUsed[From[w]] = true;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	int32 NumLaid = 0;
	for (int32 w = 0; w < Wants.Num(); ++w)
	{
		const FWant& W = Wants[w];
		FTile& T = Tiles[From[w]];
		const bool bSameZone = T.Zone == W.Zone && T.Whose == W.Whose;
		const bool bSame = bSameZone && T.Place == W.Place;
		const EZone Was = T.Zone;
		T.Id = W.Id;
		T.Zone = W.Zone;
		T.Whose = W.Whose;
		T.Place = W.Place;
		if (bAtOnce)
		{
			T.Seconds = 0.f;
			continue;
		}
		if (bSame)
		{
			continue;
		}
		T.From = T.Now;
		T.Start = Now;
		T.Seconds = bSameZone ? 0.14f : 0.32f;
		T.Arc = bSameZone ? 1.f : 8.f;
		if (bDealing && W.Zone == EZone::Rack)
		{
			T.Start += (W.Place % RowSlots * 2 + W.Place / RowSlots) * NumSeats * RYOkeyTable::DealGap * 0.72 + W.Whose * RYOkeyTable::DealGap;
			T.Seconds = static_cast<float>(RYOkeyTable::DealFly);
		}
		else if (W.Zone == EZone::Meld && Was == EZone::Rack)
		{
			T.Start += 0.045 * NumLaid++;
		}
		else if (W.Zone == EZone::Stock)
		{
			T.Arc = 3.f;
		}
	}
	if (bAtOnce)
	{
		UpdateTiles(0.f, true);
	}
	WakeUp();
}

// ---------------------------------------------------------------------------------------------------------------------
// Every machine: where the tiles lie

int32 AOkeyTable::LeftOf(int32 Seat) const
{
	for (int32 i = 1; i < NumSeats; ++i)
	{
		const int32 Other = (Seat + NumSeats - i) % NumSeats;
		if (Shown.Seats & (1 << Other))
		{
			return Other;
		}
	}
	return Seat;
}

FVector AOkeyTable::SlotEdge(int32 Row, int32 Column)
{
	using namespace RYOkeyTable;
	return FVector(RackX, (Column - (RowSlots - 1) / 2) * SlotWide, Top) + RackEdge[Row & 1];
}

FTransform AOkeyTable::SlotSpot(int32 Slot)
{
	using namespace RYOkeyTable;
	return FTransform(FRotationMatrix::MakeFromXZ(RackUp, RackFace).ToQuat(), SlotEdge(Slot / RowSlots, Slot % RowSlots) + RackUp * (TileLong * 0.5f));
}

FTransform AOkeyTable::Flat(const FVector& At, float ExtraYaw, bool bFaceDown) const
{
	const FQuat Turn = FRotator(0.f, SeatFrame(ViewSeat()).Rotator().Yaw + ExtraYaw, 0.f).Quaternion();
	return bFaceDown ? FTransform(Turn * FQuat(FVector::ForwardVector, UE_PI), At + FVector(0.f, 0.f, RYOkeyTable::TileThick)) : FTransform(Turn, At);
}

FBox2D AOkeyTable::MeldArea(int32 Seat) const
{
	const FTransform ToView = SeatFrame(Seat).GetRelativeTransform(SeatFrame(ViewSeat()));
	const FVector A = ToView.TransformPosition(FVector(RYOkeyTable::AreaOfSeat.Min, 0.0));
	const FVector B = ToView.TransformPosition(FVector(RYOkeyTable::AreaOfSeat.Max, 0.0));
	return FBox2D(FVector2D(FMath::Min(A.X, B.X), FMath::Min(A.Y, B.Y)), FVector2D(FMath::Max(A.X, B.X), FMath::Max(A.Y, B.Y)));
}

void AOkeyTable::LayOutMelds()
{
	using namespace RYOkeyTable;
	MeldSpots.SetNum(Shown.Melds.Num());
	for (int32 s = 0; s < NumSeats; ++s)
	{
		// From left to right and from the far side to the near one, as one reads
		const FBox2D Area = MeldArea(s);
		const float Wide = static_cast<float>(Area.Max.Y - Area.Min.Y);
		const float Deep = static_cast<float>(Area.Max.X - Area.Min.X);
		float Along = 0.f;
		int32 Row = 0;
		TArray<TPair<int32, int32>> Rows;
		for (int32 m = 0; m < Shown.Melds.Num(); ++m)
		{
			if (Shown.Melds[m].Owner != s)
			{
				continue;
			}
			FMeldSpot& Spot = MeldSpots[m];
			Spot.Num = FMath::Max(1, Shown.Melds[m].Tiles.Num());
			Spot.Step = FMath::Min(TileWide, Wide / Spot.Num);
			if (Along > 0.f && Along + Spot.Num * Spot.Step > Wide)
			{
				Along = 0.f;
				++Row;
			}
			Spot.First.Y = Area.Min.Y + Along + Spot.Step * 0.5f;
			Along += Spot.Num * Spot.Step + MeldGap;
			Rows.Add({ m, Row });
		}
		const float Step = Row > 0 ? FMath::Min(RowStep, (Deep - TileLong) / Row) : RowStep;
		for (const TPair<int32, int32>& At : Rows)
		{
			MeldSpots[At.Key].First.X = Area.Max.X - TileLong * 0.5f - At.Value * Step;
		}
	}
}

FVector AOkeyTable::ThrownSpot(int32 Seat, int32 Place, int32 Count) const
{
	using namespace RYOkeyTable;
	const int32 Below = FMath::Max(0, Place - FMath::Max(0, Count - ThrownHigh));
	return SeatFrame(Seat).TransformPosition(FVector(ThrownPile, Top + 0.02f + Below * TileThick));
}

bool AOkeyTable::IsAtThrown(int32 Seat, const FVector& Eye, const FVector& Dir) const
{
	using namespace RYOkeyTable;
	// A little more than the tiles themselves, from the cloth to the top of the pile
	const FVector Foot = SeatFrame(LocalSeat).InverseTransformPosition(ThrownSpot(Seat, 0, 1));
	const FVector Half(TileLong * 0.5f + 1.8f, TileWide * 0.5f + 1.8f, 0.f);
	const FBox Pile(Foot - Half, Foot + Half + FVector(0.f, 0.f, FMath::Clamp(NumThrown(Seat), 1, ThrownHigh) * TileThick + 0.6f));
	return FMath::LineBoxIntersection(Pile, Eye, Eye + Dir * 300.f, Dir * 300.f);
}

FTransform AOkeyTable::HomeOf(const FTile& Tile) const
{
	using namespace RYOkeyTable;
	const FTransform View = SeatFrame(ViewSeat());
	switch (Tile.Zone)
	{
	case EZone::Rack:
	{
		if (Tile.Whose == LocalSeat && Tile.Id != RYOkey::Closed)
		{
			if (Tile.Id == Held)
			{
				if (AimAt == EAim::Slot)
				{
					const FTransform Slot = SlotSpot(AimIndex);
					return FTransform(Slot.GetRotation(), Slot.GetLocation() + RackFace * 1.6f + RackUp * 0.8f) * SeatFrame(LocalSeat);
				}
				// Over a pile of thrown tiles it hovers above the last one
				if (AimAt == EAim::OwnThrown || (AimAt == EAim::Left && Tile.Id == Shown.Taken))
				{
					const int32 Whose = AimAt == EAim::OwnThrown ? LocalSeat : LeftOf(LocalSeat);
					return Flat(ThrownSpot(Whose, NumThrown(Whose), NumThrown(Whose) + 1) + FVector(0.f, 0.f, 2.6f));
				}
				// Under the pointer, and a little nearer to him than the table
				return Flat(FMath::Lerp(AimSpot, GetActorTransform().InverseTransformPosition(PointerAim().ViewLoc), 0.05f));
			}
			if (Tile.Id == SentTile)
			{
				if (AimAt == EAim::OwnThrown || AimAt == EAim::Left)
				{
					const int32 Whose = AimAt == EAim::OwnThrown ? LocalSeat : LeftOf(LocalSeat);
					return Flat(ThrownSpot(Whose, NumThrown(Whose), NumThrown(Whose) + 1));
				}
				return Flat(FVector(AimSpot.X, AimSpot.Y, Top + 0.05f));
			}
			const bool bPointed = Held == RYOkey::Closed && AimAt == EAim::Slot && AimIndex == Tile.Place;
			const FTransform Slot = SlotSpot(Tile.Place);
			return FTransform(Slot.GetRotation(), Slot.GetLocation() + RackUp * (bPointed ? 0.7f : 0.f)) * SeatFrame(LocalSeat);
		}
		return SlotSpot(Tile.Place) * SeatFrame(Tile.Whose);
	}
	case EZone::Thrown:
	{
		// One on top of the other, put down by hand: none quite straight
		const int32 Count = NumThrown(Tile.Whose);
		const int32 Seed = Shown.Game * 128 + Tile.Id;
		FTransform At = Flat(ThrownSpot(Tile.Whose & 3, Tile.Place, Count) + FVector(Messy(Seed, 5) * 0.16f, Messy(Seed, 6) * 0.16f, 0.f), Messy(Seed, 1) * 5.f);
		if (Tile.Place < Count - ThrownHigh)
		{
			At.SetScale3D(FVector(0.6f)); // out of sight inside the lowest one
		}
		return At;
	}
	case EZone::Meld:
		if (MeldSpots.IsValidIndex(Tile.Whose))
		{
			const FMeldSpot& Spot = MeldSpots[Tile.Whose];
			const float Over = Spot.Step < TileWide - 0.1f ? Tile.Place * 0.12f : 0.f; // too many side by side: each one a little over the last
			return Flat(View.TransformPosition(FVector(Spot.First.X, Spot.First.Y + Tile.Place * Spot.Step, Top + 0.02f + Over)), Messy(Tile.Id, 3) * 0.8f);
		}
		break;
	case EZone::Middle:
		return Flat(View.TransformPosition(FVector(Tile.Place == 0 ? IndicatorSpot : FinishSpot, Top + 0.02f)));
	default:
		break;
	}
	// The stock: stacks of five, taken from the end
	const double Time = GetWorld()->GetTimeSeconds();
	if (Time >= ShuffleStart && Time < ShuffleStart + ShuffleTime * 0.85)
	{
		// Stirred with both hands: two whirls that turn against each other
		const float T = static_cast<float>(Time - ShuffleStart);
		const float Side = Tile.Place % 2 == 0 ? 1.f : -1.f;
		const float Out = 3.5f + 9.f * FMath::Sqrt(FMath::Abs(Messy(Tile.Place, 7)));
		const float Turn = Messy(Tile.Place, 8) * UE_PI + Side * T * (5.2f - Out * 0.2f);
		const FVector At(FMath::Cos(Turn) * Out + Messy(Tile.Place, 9) * 2.f, Side * 9.f + FMath::Sin(Turn) * Out, Top + 0.05f + Tile.Place % 4 * 1.15f);
		return Flat(At, Messy(Tile.Place, 10) * 180.f + Side * T * 170.f, true);
	}
	const int32 Stack = Tile.Place / StockHigh;
	const FVector2D In(StockFar - Stack / StockWide * RowStep, (Stack % StockWide - (StockWide - 1) * 0.5f) * TileWide);
	return Flat(View.TransformPosition(FVector(In, Top + 0.02f + Tile.Place % StockHigh * TileThick)), Messy(Tile.Place, 4) * 1.5f, true);
}

void AOkeyTable::UpdateTiles(float DeltaSeconds, bool bAtOnce)
{
	if (GetNetMode() == NM_DedicatedServer || TileMesh->GetInstanceCount() != Tiles.Num())
	{
		return;
	}
	const double Time = GetWorld()->GetTimeSeconds();
	const float Follow = bAtOnce ? 1.f : 1.f - FMath::Exp(-18.f * DeltaSeconds);
	const bool bMine = IsMyTurn();
	const uint8 Left = LocalSeat != INDEX_NONE && Shown.Phase == EOkeyPhase::Play ? static_cast<uint8>(LeftOf(LocalSeat)) : 255;
	const float Pulse = 0.35f + 0.2f * static_cast<float>(FMath::Sin(Time * 4.0));
	int32 TopOfStock = -1;
	for (const FTile& Tile : Tiles)
	{
		TopOfStock = Tile.Zone == EZone::Stock ? FMath::Max<int32>(TopOfStock, Tile.Place) : TopOfStock;
	}
	bool bDirty = false;
	for (int32 Index = 0; Index < Tiles.Num(); ++Index)
	{
		FTile& Tile = Tiles[Index];
		const FTransform Home = HomeOf(Tile);
		FTransform Next = Home;
		const float Way = Tile.Seconds > 0.f ? static_cast<float>((Time - Tile.Start) / Tile.Seconds) : 1.f;
		const bool bHeld = Tile.Id != RYOkey::Closed && Tile.Id == Held;
		if (!bAtOnce && Way < 1.f && !bHeld)
		{
			const float Ease = 1.f - FMath::Square(1.f - FMath::Max(0.f, Way));
			Next.SetLocation(FMath::Lerp(Tile.From.GetLocation(), Home.GetLocation(), Ease) + FVector(0.f, 0.f, FMath::Sin(Ease * UE_PI) * Tile.Arc));
			Next.SetRotation(FQuat::Slerp(Tile.From.GetRotation(), Home.GetRotation(), Ease));
		}
		else
		{
			Tile.Seconds = 0.f;
			if (!bAtOnce)
			{
				const float Quick = bHeld ? FMath::Min(1.f, Follow * 1.8f) : Follow;
				Next.SetLocation(FMath::Lerp(Tile.Now.GetLocation(), Home.GetLocation(), Quick));
				Next.SetRotation(FQuat::Slerp(Tile.Now.GetRotation(), Home.GetRotation(), Quick));
			}
		}

		// What can be done now shines: the stock and the neighbour's tile when he has to take one, the tile under the pointer, his okeys
		float Shine = 0.f;
		if (Tile.Zone == EZone::Rack && Tile.Whose == LocalSeat && Tile.Id != RYOkey::Closed)
		{
			const bool bPointed = bHeld || (Held == RYOkey::Closed && AimAt == EAim::Slot && AimIndex == Tile.Place);
			Shine = bPointed ? 1.f : Tile.Id == Shown.Taken ? Pulse + 0.2f : RYOkey::IsOkey(Tile.Id, Shown.Indicator) ? 0.35f : 0.f;
		}
		else if (bMine && Shown.bMustDraw && Held == RYOkey::Closed)
		{
			if (Tile.Zone == EZone::Stock && Tile.Place == TopOfStock)
			{
				Shine = AimAt == EAim::Stock ? 1.f : Pulse;
			}
			else if (Tile.Zone == EZone::Thrown && Tile.Whose == Left && Tile.Place == Shown.Thrown[Left & 3].Tiles.Num() - 1)
			{
				Shine = AimAt == EAim::Left ? 1.f : Pulse * 0.7f;
			}
		}
		const float Glow = FMath::Lerp(Tile.Glow, Shine, Follow);
		Tile.Glow = Glow < 0.004f ? 0.f : Glow;

		if (bAtOnce || !Next.Equals(Tile.Now, 0.0005f))
		{
			Tile.Now = Next;
			TileMesh->UpdateInstanceTransform(Index, Next, false, false, bAtOnce);
			bDirty = true;
		}
		const uint8 Face = RYOkey::FaceOf(Tile.Id);
		if (Tile.DrawnFace != Face)
		{
			Tile.DrawnFace = Face;
			TileMesh->SetCustomDataValue(Index, 0, static_cast<float>(Face), false);
			bDirty = true;
		}
		// Whoever sits with his back to the light has to read his tiles as well: only on his own machine
		const float Read = LocalSeat == INDEX_NONE || Face == RYOkey::BlankFace ? 0.f : Tile.Zone == EZone::Rack ? 1.f : 0.6f;
		if (Tile.DrawnRead != Read)
		{
			Tile.DrawnRead = Read;
			TileMesh->SetCustomDataValue(Index, 2, Read, false);
			bDirty = true;
		}
		if (FMath::Abs(Tile.DrawnGlow - Tile.Glow) > 0.003f)
		{
			Tile.DrawnGlow = Tile.Glow;
			TileMesh->SetCustomDataValue(Index, 1, Tile.Glow, false);
			bDirty = true;
		}
	}
	if (bDirty)
	{
		TileMesh->MarkRenderStateDirty();
	}
}

void AOkeyTable::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double Now = GetWorld()->GetTimeSeconds();
	const bool bNewTiles = SyncRack();
	if (DealAt > 0.0 && Now >= DealAt)
	{
		DealAt = 0.0;
		Settle(true, false);
		SettledAt = Now + 3.5;
	}
	else if (bNewTiles && DealAt <= 0.0)
	{
		Settle(false, false);
	}
	if (SentTile != RYOkey::Closed && Now - SentTime > 1.2)
	{
		SentTile = RYOkey::Closed; // refused: back on the rack
	}
	UpdateTiles(DeltaSeconds, false);
	const bool bStools = UpdateStools(DeltaSeconds, false);
	// Still: nothing on its way and nobody of this machine sits here
	SetActorTickEnabled(bStools || LocalPlayer() || DealAt > 0.0 || Now < SettledAt);
}

// ---------------------------------------------------------------------------------------------------------------------
// The local player: his rack

bool AOkeyTable::SyncRack()
{
	const ACH_Prisoner* Me = LocalPlayer();
	const URYTactileComponent* Tactile = Me ? Me->GetTactileComponent() : nullptr;
	const TArray<uint8> Hand = Tactile && LocalSeat != INDEX_NONE && Shown.Phase != EOkeyPhase::Open ? Tactile->GetStationPrivate() : TArray<uint8>();
	bool bChanged = false;
	TArray<uint8> New = Hand;
	for (uint8& Slot : Rack)
	{
		if (Slot != RYOkey::Closed && New.RemoveSingle(Slot) == 0)
		{
			Slot = RYOkey::Closed;
			bChanged = true;
		}
	}
	if (New.Num() > 1)
	{
		// More than one tile at once is a new hand: by colour and number, from the left on the back row
		New = Hand;
		New.Sort([](const uint8 A, const uint8 B) { const uint8 FaceA = RYOkey::FaceOf(A), FaceB = RYOkey::FaceOf(B); return FaceA != FaceB ? FaceA < FaceB : A < B; });
		for (uint8& Slot : Rack)
		{
			Slot = RYOkey::Closed;
		}
		const int32 InRow = FMath::Min(RowSlots, (New.Num() + 1) / 2);
		for (int32 i = 0; i < New.Num() && i < NumSlots; ++i)
		{
			Rack[(i < InRow ? RowSlots : 0) + i % InRow + (RowSlots - InRow) / 2] = New[i];
		}
		bNextPairs = false;
		bChanged = true;
	}
	else
	{
		for (const uint8 Tile : New)
		{
			// Where it touches nothing, from the right end of the front row; otherwise any free place
			int32 Free = INDEX_NONE;
			for (int32 k = 0; k < NumSlots && Free == INDEX_NONE; ++k)
			{
				const int32 Slot = (k < RowSlots ? 0 : RowSlots) + RowSlots - 1 - k % RowSlots;
				const int32 Column = Slot % RowSlots;
				if (Rack[Slot] == RYOkey::Closed && (Column == 0 || Rack[Slot - 1] == RYOkey::Closed) && (Column == RowSlots - 1 || Rack[Slot + 1] == RYOkey::Closed))
				{
					Free = Slot;
				}
			}
			for (int32 k = NumSlots - 1; k >= 0 && Free == INDEX_NONE; --k)
			{
				Free = Rack[k] == RYOkey::Closed ? k : INDEX_NONE;
			}
			if (Free != INDEX_NONE)
			{
				Rack[Free] = Tile;
				bChanged = true;
			}
		}
	}
	if (bChanged)
	{
		if (Held != RYOkey::Closed && !Hand.Contains(Held))
		{
			Held = RYOkey::Closed;
		}
		if (SentTile != RYOkey::Closed && !Hand.Contains(SentTile))
		{
			SentTile = RYOkey::Closed;
		}
		ReadRack();
	}
	return bChanged;
}

void AOkeyTable::ArrangeRack(bool bPairs)
{
	TArray<uint8> Hand;
	for (const uint8 Tile : Rack)
	{
		if (Tile != RYOkey::Closed)
		{
			Hand.Add(Tile);
		}
	}
	TArray<FRYOkeyGame::FGroup> Groups;
	TArray<uint8> Rest;
	FRYOkeyGame::Arrange(Shown.bHundred ? ERYOkeyMode::Hundred : ERYOkeyMode::Plain, Hand, Shown.Indicator, bPairs, Groups, Rest);
	// Every group with a hole beside it; if that does not fit the loose tiles stand close together, and in the end everything does
	for (int32 Tight = 0; Tight < 3; ++Tight)
	{
		uint8 Next[NumSlots];
		for (uint8& Slot : Next)
		{
			Slot = RYOkey::Closed;
		}
		int32 At = 0; // 0..14 the back row, then the front row
		bool bFits = true;
		const auto Put = [&Next, &At, &bFits](const uint8* From, int32 Num)
		{
			if (At % RowSlots + Num > RowSlots)
			{
				At = (At / RowSlots + 1) * RowSlots;
			}
			for (int32 i = 0; i < Num; ++i, ++At)
			{
				if (At >= NumSlots)
				{
					bFits = false;
					return;
				}
				Next[(At + RowSlots) % NumSlots] = From[i];
			}
		};
		for (const FRYOkeyGame::FGroup& Group : Groups)
		{
			if (Tight < 2)
			{
				Put(Group.GetData(), Group.Num());
				At += At % RowSlots != 0 ? 1 : 0;
			}
			else
			{
				for (const uint8& Tile : Group)
				{
					Put(&Tile, 1);
				}
			}
		}
		for (int32 i = 0; i < Rest.Num(); ++i)
		{
			Put(&Rest[i], 1);
			// Loose tiles of another colour stand apart
			const bool bOther = i + 1 < Rest.Num() && RYOkey::FaceOf(Rest[i]) / 13 != RYOkey::FaceOf(Rest[i + 1]) / 13;
			At += Tight == 0 && bOther && At % RowSlots != 0 ? 1 : 0;
		}
		if (bFits)
		{
			FMemory::Memcpy(Rack, Next, sizeof(Rack));
			break;
		}
	}
	ReadRack();
	Settle(false, false);
	PlaySoundAt(OneOf(TileSounds), SeatFrame(FMath::Max(0, LocalSeat)).TransformPosition(FVector(RYOkeyTable::RackX, 0.f, RYOkeyTable::Top + 4.f)), 0.5f);
}

void AOkeyTable::MoveOnRack(uint8 Tile, int32 Slot)
{
	int32 From = INDEX_NONE;
	for (int32 i = 0; i < NumSlots; ++i)
	{
		From = Rack[i] == Tile ? i : From;
	}
	if (From == INDEX_NONE || Slot < 0 || Slot >= NumSlots || From == Slot)
	{
		return;
	}
	Rack[From] = RYOkey::Closed;
	if (Rack[Slot] != RYOkey::Closed)
	{
		// The tiles between here and the nearest hole of this row move over by one
		const int32 First = Slot / RowSlots * RowSlots, Last = First + RowSlots - 1;
		int32 Hole = INDEX_NONE;
		for (int32 Far = 1; Far < RowSlots && Hole == INDEX_NONE; ++Far)
		{
			Hole = Slot + Far <= Last && Rack[Slot + Far] == RYOkey::Closed ? Slot + Far : Slot - Far >= First && Rack[Slot - Far] == RYOkey::Closed ? Slot - Far : INDEX_NONE;
		}
		if (Hole == INDEX_NONE)
		{
			Rack[From] = Rack[Slot]; // full: the two change places
		}
		else
		{
			const int32 Step = Hole > Slot ? -1 : 1;
			for (int32 i = Hole; i != Slot; i += Step)
			{
				Rack[i] = Rack[i + Step];
			}
		}
	}
	Rack[Slot] = Tile;
	ReadRack();
	Settle(false, false);
}

void AOkeyTable::ReadRack()
{
	RackRuns.Reset();
	RackPairs.Reset();
	RackSum = 0;
	const ERYOkeyMode Mode = Shown.bHundred ? ERYOkeyMode::Hundred : ERYOkeyMode::Plain;
	for (int32 Row = 0; Row < 2; ++Row)
	{
		for (int32 First = 0; First < RowSlots;)
		{
			TArray<uint8> Line;
			for (int32 i = First; i < RowSlots && Rack[Row * RowSlots + i] != RYOkey::Closed; ++i)
			{
				Line.Add(Rack[Row * RowSlots + i]);
			}
			const int32 Num = Line.Num();
			First += Num + 1;
			// The best way to cut this line into groups, once for runs and sets, once for pairs
			for (int32 Kind = 0; Kind < 2 && Num >= 2; ++Kind)
			{
				TArray<int32> Best, Cut;
				Best.Init(0, Num + 1);
				Cut.Init(0, Num + 1);
				for (int32 End = 1; End <= Num; ++End)
				{
					Best[End] = Best[End - 1];
					for (int32 Size = Kind == 0 ? 3 : 2; Size <= (Kind == 0 ? FMath::Min(End, 13) : FMath::Min(End, 2)); ++Size)
					{
						const FRYOkeyGame::FGroup Group(&Line[End - Size], Size);
						const int32 Sum = Kind == 0 ? FRYOkeyGame::SumOf(Mode, Group, Shown.Indicator) : FRYOkeyGame::IsPair(Group, Shown.Indicator) ? 1 : 0;
						const int32 Worth = Sum <= 0 ? 0 : Shown.bHundred || Kind == 1 ? Sum : Size;
						if (Worth > 0 && Best[End - Size] + Worth > Best[End])
						{
							Best[End] = Best[End - Size] + Worth;
							Cut[End] = Size;
						}
					}
				}
				for (int32 End = Num; End > 0;)
				{
					if (Cut[End] == 0)
					{
						--End;
						continue;
					}
					const FRYOkeyGame::FGroup Group(&Line[End - Cut[End]], Cut[End]);
					(Kind == 0 ? RackRuns : RackPairs).Add(Group);
					RackSum += Kind == 0 ? FRYOkeyGame::SumOf(Mode, Group, Shown.Indicator) : 0;
					End -= Cut[End];
				}
			}
		}
	}
}

FString AOkeyTable::TileName(uint8 Face)
{
	static const TCHAR* Colours[] = { TEXT("Kırmızı"), TEXT("Siyah"), TEXT("Mavi"), TEXT("Sarı") };
	return Face < RYOkey::FalseFace ? FString::Printf(TEXT("%s %d"), Colours[RYOkey::ColourOfFace(Face)], RYOkey::NumberOfFace(Face)) : FString(TEXT("Sahte Okey"));
}

// ---------------------------------------------------------------------------------------------------------------------
// The local player: looking and working

bool AOkeyTable::IsMyTurn() const
{
	return LocalSeat != INDEX_NONE && Shown.Phase == EOkeyPhase::Play && Shown.Turn == LocalSeat && ServerNow() >= Shown.ReadyAt - 0.05f && DealAt <= 0.0
		&& SentTile == RYOkey::Closed;
}

bool AOkeyTable::CanOpen() const
{
	if (!Shown.bHundred || !IsMyTurn() || Shown.bMustDraw)
	{
		return false;
	}
	const int32 Bit = 1 << LocalSeat;
	return Shown.Opened & Bit ? (Shown.Pairs & Bit ? RackPairs.Num() > 0 : RackRuns.Num() > 0) : RackSum >= OpenSum || RackPairs.Num() >= OpenPairs;
}

void AOkeyTable::SendOpen()
{
	const int32 Bit = 1 << LocalSeat;
	const bool bPairs = Shown.Opened & Bit ? (Shown.Pairs & Bit) != 0 : RackSum < OpenSum;
	TArray<uint8> Layout;
	for (const FRYOkeyGame::FGroup& Group : bPairs ? RackPairs : RackRuns)
	{
		Layout.Add(static_cast<uint8>(Group.Num()));
		Layout.Append(Group);
	}
	if (URYTactileComponent* Tactile = LocalPlayer() ? LocalPlayer()->GetTactileComponent() : nullptr)
	{
		Tactile->LocalSendLayout(this, Layout);
	}
}

AOkeyTable::EAim AOkeyTable::FindAim(const FRYTactileAim& Aim, int32& OutIndex, FVector& OutSpot) const
{
	using namespace RYOkeyTable;
	OutIndex = INDEX_NONE;
	const FTransform Seat = SeatFrame(LocalSeat) * GetActorTransform();
	const FVector Eye = Seat.InverseTransformPosition(Aim.ViewLoc);
	const FVector Dir = Seat.InverseTransformVectorNoScale(Aim.ViewDir);
	if (Dir.Z > -0.05f)
	{
		return EAim::Nothing;
	}
	const FVector OnTable = Eye + Dir * ((Top + 0.8f - Eye.Z) / Dir.Z);
	OutSpot = SeatFrame(LocalSeat).TransformPosition(FVector(FMath::Clamp(OnTable.X, -46.f, 46.f), FMath::Clamp(OnTable.Y, -46.f, 46.f), Top));

	// The rack stands in front of everything
	const float Toward = FVector::DotProduct(Dir, RackFace);
	for (int32 Row = 0; Row < 2 && Toward < -0.05f; ++Row)
	{
		const FVector Edge = SlotEdge(Row, (RowSlots - 1) / 2) + RackFace * TileThick;
		const FVector P = Eye + Dir * (FVector::DotProduct(Edge - Eye, RackFace) / Toward);
		const float Up = FVector::DotProduct(P - Edge, RackUp);
		if (Up > (Row == 0 ? -1.5f : -0.6f) && Up < (Row == 0 ? TileLong : TileLong + 1.2f) && FMath::Abs(P.Y) < SlotWide * RowSlots * 0.5f + 1.f)
		{
			OutIndex = Row * RowSlots + FMath::Clamp(FMath::RoundToInt(P.Y / SlotWide) + (RowSlots - 1) / 2, 0, RowSlots - 1);
			return EAim::Slot;
		}
	}
	const FVector2D At(OnTable);
	const int32 Left = LeftOf(LocalSeat);
	if (IsAtThrown(Left, Eye, Dir))
	{
		return EAim::Left;
	}
	if ((At.X < -34.f && At.X > -49.f && At.Y > 24.f && At.Y < 49.f) || IsAtThrown(LocalSeat, Eye, Dir))
	{
		return EAim::OwnThrown;
	}
	for (int32 m = 0; m < MeldSpots.Num(); ++m)
	{
		const FMeldSpot& Spot = MeldSpots[m];
		if (FMath::Abs(At.X - Spot.First.X) < RowStep * 0.5f && At.Y > Spot.First.Y - Spot.Step * 0.5f - 0.8f && At.Y < Spot.First.Y + (Spot.Num - 0.5f) * Spot.Step + 0.8f)
		{
			OutIndex = m;
			return EAim::Meld;
		}
	}
	if (FMath::Abs(At.X) < MiddleHalf + 0.5f && FMath::Abs(At.Y) < MiddleHalf + 0.8f)
	{
		return Held == RYOkey::Closed ? EAim::Stock : EAim::Middle;
	}
	return AreaOfSeat.ExpandBy(0.8).IsInside(At) ? EAim::OwnArea : EAim::Nothing;
}

void AOkeyTable::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	Super::TactileLocalBegin(Prisoner);
	Held = SentTile = RYOkey::Closed;
	AimAt = EAim::Nothing;
	Settle(false, true); // everything lies upright for him from now on
}

void AOkeyTable::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	Super::TactileLocalEnd(Prisoner);
	Held = SentTile = RYOkey::Closed;
	AimAt = EAim::Nothing;
	SyncRack();
	Settle(false, false);
	SettledAt = GetWorld()->GetTimeSeconds() + 1.5;
}

void AOkeyTable::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	const int32 Seat = LocalSeat;
	Super::TactileLocalTick(Prisoner, DeltaSeconds, Aim);
	if (Seat != LocalSeat) // it arrived after the session
	{
		SyncRack();
		Settle(false, true);
	}
	if (LocalSeat == INDEX_NONE)
	{
		AimAt = EAim::Nothing;
		return;
	}
	if (SentTile == RYOkey::Closed)
	{
		AimAt = FindAim(PointerAim(), AimIndex, AimSpot);
	}
}

bool AOkeyTable::TactileLocalScroll(ACH_Prisoner* Prisoner, int32 Up)
{
	if (LocalSeat == INDEX_NONE || Shown.Phase != EOkeyPhase::Play || DealAt > 0.0 || SentTile != RYOkey::Closed)
	{
		return false;
	}
	// Down: to the next tile on the right, from the end of the upper row to the lower one. With a tile in the hand every place counts.
	const auto Turned = [](int32 At) { return (At + RowSlots) % NumSlots; }; // 0: the left end of the upper row
	const int32 Step = Up > 0 ? -1 : 1;
	int32 At = AimAt == EAim::Slot && AimIndex >= 0 && AimIndex < NumSlots ? Turned(AimIndex) : Step > 0 ? -1 : NumSlots;
	for (int32 i = 0; i < NumSlots; ++i)
	{
		At = (At + Step + NumSlots) % NumSlots;
		const int32 Slot = Turned(At);
		if (Held != RYOkey::Closed || Rack[Slot] != RYOkey::Closed)
		{
			const FVector Face = SlotSpot(Slot).GetLocation() + RYOkeyTable::RackFace * RYOkeyTable::TileThick;
			PointAt((SeatFrame(LocalSeat) * GetActorTransform()).TransformPosition(Face));
			AimAt = EAim::Slot;
			AimIndex = Slot;
			break;
		}
	}
	return true;
}

void AOkeyTable::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (!Tactile || LocalSeat == INDEX_NONE)
	{
		return;
	}
	if (Action == ERYTactileAction::Release)
	{
		DropHeld();
		return;
	}
	if (Shown.Phase != EOkeyPhase::Play)
	{
		if (ServerNow() < Shown.ReadyAt)
		{
			return; // that click was still meant for a tile
		}
		if (Action == ERYTactileAction::Press || Action == ERYTactileAction::AltPress)
		{
			const int32 Asked = AskChoice(LocalSeat, Action == ERYTactileAction::AltPress);
			Tactile->LocalSendChoice(this, Asked != INDEX_NONE ? Asked : DealChoice);
		}
		return;
	}
	if (DealAt > 0.0)
	{
		return;
	}
	if (Action == ERYTactileAction::AltPress && Held == RYOkey::Closed)
	{
		ArrangeRack(bNextPairs);
		bNextPairs = !bNextPairs;
	}
	else if (Action == ERYTactileAction::Press && SentTile == RYOkey::Closed)
	{
		AimAt = FindAim(PointerAim(), AimIndex, AimSpot);
		switch (AimAt)
		{
		case EAim::Slot:
			Held = Rack[AimIndex];
			break;
		case EAim::Stock:
			if (IsMyTurn() && Shown.bMustDraw)
			{
				Tactile->LocalSendChoice(this, DrawChoice);
			}
			break;
		case EAim::Left:
			if (IsMyTurn() && Shown.bMustDraw)
			{
				Tactile->LocalSendChoice(this, TakeChoice);
			}
			break;
		case EAim::OwnArea:
		case EAim::Meld:
			if (CanOpen())
			{
				SendOpen();
			}
			break;
		default:
			break;
		}
	}
}

void AOkeyTable::DropHeld()
{
	const uint8 Tile = Held;
	Held = RYOkey::Closed;
	URYTactileComponent* Tactile = LocalPlayer() ? LocalPlayer()->GetTactileComponent() : nullptr;
	if (Tile == RYOkey::Closed || !Tactile)
	{
		return;
	}
	if (AimAt == EAim::Slot)
	{
		MoveOnRack(Tile, AimIndex);
		PlaySoundAt(OneOf(TileSounds), SeatFrame(LocalSeat).TransformPosition(SlotEdge(0, AimIndex % RowSlots)), 0.35f);
		return;
	}
	int32 Choice = INDEX_NONE;
	if (IsMyTurn())
	{
		if (AimAt == EAim::OwnThrown)
		{
			Choice = DiscardChoice + Tile;
		}
		else if (AimAt == EAim::Middle && !Shown.bHundred)
		{
			Choice = FinishChoice + Tile;
		}
		else if (AimAt == EAim::Meld && Shown.bHundred)
		{
			Choice = AddChoice + AimIndex * 200 + Tile;
		}
		else if (AimAt == EAim::Left && Tile == Shown.Taken)
		{
			Choice = GiveBackChoice;
		}
	}
	if (Choice != INDEX_NONE)
	{
		SentTile = Tile; // it stays where he put it until the server has answered
		SentTime = GetWorld()->GetTimeSeconds();
		Tactile->LocalSendChoice(this, Choice);
	}
}

#if WITH_EDITOR
void AOkeyTable::LayOutForPicture(bool bHundred, int32 Players, int32 Turns, int32 Seat, int32 Seed)
{
	FRandomStream Stream(Seed);
	Shown = FOkeyShown();
	Shown.bHundred = bHundred;
	Shown.Phase = EOkeyPhase::Play;
	Order.Reset();
	for (int32 i = 0; i < Players; ++i)
	{
		Order.Add(Players == 2 ? i * 2 : i);
		Shown.Seats |= 1 << Order[i];
	}
	Rules = FRYOkeyGame();
	Rules.Start(bHundred ? ERYOkeyMode::Hundred : ERYOkeyMode::Plain, Players, 0, [&Stream]() { return Stream.GetUnsignedInt(); });
	for (int32 n = 0; n < Turns && Rules.IsRunning(); ++n)
	{
		const int32 Player = Rules.GetTurn();
		Rules.DrawStock(Player);
		TArray<FRYOkeyGame::FGroup> Groups;
		TArray<uint8> Rest;
		FRYOkeyGame::Arrange(Rules.GetMode(), Rules.GetHand(Player), Rules.GetIndicator(), false, Groups, Rest);
		if (bHundred)
		{
			Rules.Open(Player, Groups);
		}
		else if (const uint8 Last = FRYOkeyGame::FindFinish(Rules.GetHand(Player), Rules.GetIndicator()); Last != RYOkey::Closed && Rules.Finish(Player, Last) == ERYOkeyNo::Yes)
		{
			Shown.Phase = EOkeyPhase::Result;
			Shown.MoveKind = EOkeyMove::Finish;
			Shown.MoveTile = Last;
			break;
		}
		Rules.Discard(Player, Rules.PickDiscard(Player));
	}
	if (Rules.IsOver())
	{
		Shown.Phase = EOkeyPhase::Result;
	}
	LocalSeat = Seat;
	if (Tiles.Num() != RYOkey::NumTiles)
	{
		MakeTiles();
		LayTheTable();
	}
	Publish(false);
	DealAt = 0.0;
	const TArray<uint8> Hand = PlayerOfSeat(Seat) != INDEX_NONE && Shown.InHand[Seat] > 0 ? Rules.GetHand(PlayerOfSeat(Seat)) : TArray<uint8>();
	for (int32 i = 0; i < NumSlots; ++i)
	{
		Rack[i] = Hand.IsValidIndex(i) ? Hand[i] : RYOkey::Closed;
	}
	ArrangeRack(false);
	Settle(false, true);
	UE_LOG(LogTemp, Warning, TEXT("[OKEY] phase %d, stock %d, groups on the table %d, sum on the rack %d, pairs %d"), static_cast<int32>(Shown.Phase), Shown.Stock, Shown.Melds.Num(), RackSum,
		RackPairs.Num());
}
#endif

// ---------------------------------------------------------------------------------------------------------------------
// The panel

bool AOkeyTable::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const int32 Me = SeatOf(Local);
	if (Me == INDEX_NONE)
	{
		return false;
	}
	Out.Title = Shown.bHundred ? INVTEXT("101 OKEY") : INVTEXT("DÜZ OKEY");
	Out.bPanelAside = true;
	Out.AsideHeight = PanelHeight;
	const int32 Seated = NumSeated();
	const float Now = ServerNow();
	const bool bMine = Shown.Turn == Me;
	const int32 Bit = 1 << Me;
	const FText LMB = INVTEXT("LMB"), RMB = INVTEXT("RMB");

	if (Shown.bHundred)
	{
		Out.TallyDone = Shown.Hands;
		Out.TallyOf = HundredHands;
	}

	// Whoever sat down after the hand has nothing to do with its result: he sees what he waits for
	if (Shown.Phase == EOkeyPhase::Open || (Shown.Phase == EOkeyPhase::Result && !HasPlayed(Me)))
	{
		const FString Scores = ScoresOf(Shown.Total, FirstTotal(), Me);
		Out.Subtitle = !Scores.IsEmpty() ? FText::FromString(Scores)
			: FText::FromString(Shown.bHundred ? FString::Printf(TEXT("2, 3 ya da 4 kişi, %d el, az puan kazanır"), HundredHands) : FString::Printf(TEXT("2, 3 ya da 4 kişi, %d puandan düşülür"), StartPoints));
		Out.Status = Seated < 2 ? INVTEXT("Rakip bekleniyor") : FText::FromString(FString::Printf(TEXT("%d kişi hazır"), Seated));
		Out.StatusTone = Seated < 2 ? ERYTactileHudTone::Neutral : ERYTactileHudTone::Good;
	}
	else
	{
		TArray<FString> Lines;
		const bool bResult = Shown.Phase == EOkeyPhase::Result;
		if (!bResult)
		{
			Lines.Add(FString::Printf(TEXT("Okey: %s, yerde %d taş"), *TileName(RYOkey::OkeyFace(Shown.Indicator)), Shown.Stock));
		}
		for (int32 i = 0; i < NumSeats; ++i)
		{
			const int32 Seat = (Me + i) % NumSeats;
			if (!(Shown.Seats & (1 << Seat)))
			{
				continue;
			}
			const FString Name = Shown.Joined & (1 << Seat) ? FString(TEXT("Kalkan oyuncu")) : NameFor(Seat, Me);
			if (bResult && (!Sitters[Seat] || !HasPlayed(Seat)))
			{
				Lines.Add(FString::Printf(TEXT("%s: %+d"), *Name, Shown.Points[Seat])); // nobody's count
			}
			else if (bResult)
			{
				Lines.Add(FString::Printf(TEXT("%s: %+d, %s %d"), *Name, Shown.Points[Seat], Shown.bHundred ? TEXT("toplam") : TEXT("kalan"), Shown.Total[Seat]));
			}
			else if (Shown.bHundred)
			{
				Lines.Add(FString::Printf(TEXT("%s: %d puan%s%s"), *Name, Shown.Total[Seat] + Shown.Penalty[Seat],
					Shown.Opened & (1 << Seat) ? (Shown.Pairs & (1 << Seat) ? TEXT(", çift açtı") : TEXT(", açtı")) : TEXT(""), Shown.Penalty[Seat] > 0 ? TEXT(", cezalı") : TEXT("")));
			}
			else
			{
				Lines.Add(FString::Printf(TEXT("%s: %d puan"), *Name, Shown.Total[Seat]));
			}
		}
		Out.Subtitle = FText::FromString(FString::Join(Lines, TEXT("\n")));

		if (bResult)
		{
			const bool bWon = Shown.Winner == Me;
			Out.Status = Shown.Winner == 255 ? INVTEXT("Taşlar bitti, kazanan yok")
				: bWon ? (Shown.bDouble ? INVTEXT("Çifte bitirdin!") : INVTEXT("Bitirdin!"))
				: FText::FromString(FString::Printf(TEXT("%s %s"), *NameFor(Shown.Winner, Me), Shown.bDouble ? TEXT("çifte bitirdi") : TEXT("bitirdi")));
			Out.StatusTone = Shown.Winner == 255 ? ERYTactileHudTone::Neutral : bWon ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
			if (Shown.bCountOver)
			{
				const bool bMatch = (Shown.Champion & Bit) != 0;
				Out.Status = bMatch ? INVTEXT("Maçı kazandın!") : FText::FromString(FString::Printf(TEXT("Maçı %s kazandı"), *ChampionNames(Me)));
				Out.StatusTone = bMatch ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
			}
		}
		else if (Now >= Shown.ReadyAt)
		{
			const bool bUse = bMine && Shown.Taken != RYOkey::Closed;
			Out.Status = !bMine ? FText::FromString(FString::Printf(TEXT("Sıra: %s"), *NameFor(Shown.Turn & 3, Me)))
				: Shown.bMustDraw ? INVTEXT("Sıra sende: taş çek") : bUse ? (Shown.MoveKind == EOkeyMove::Take ? INVTEXT("Aldığın taşı kullan ya da yerine bırak") : INVTEXT("Aldığın taşı da kullanmalısın")) : INVTEXT("Sıra sende: taş at");
			Out.StatusTone = bUse ? ERYTactileHudTone::Warn : bMine ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
			const float Left = FMath::Max(0.f, Shown.TurnEnd - Now);
			if (Left < 10.f || bMine)
			{
				Out.Meters.Add(ClockMeter(Left, Shown.TurnWhole));
			}
		}
		if (!bResult && Shown.bHundred && !(Shown.Opened & Bit))
		{
			FRYTactileHudMeter Sum;
			Sum.Label = INVTEXT("Seri");
			Sum.Value = FMath::Clamp(static_cast<float>(RackSum) / FMath::Max(1, OpenSum), 0.f, 1.f);
			Sum.ValueText = FText::FromString(FString::Printf(TEXT("%d / %d"), RackSum, OpenSum));
			Sum.Tone = RackSum >= OpenSum ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
			Out.Meters.Add(Sum);
			FRYTactileHudMeter Pairs;
			Pairs.Label = INVTEXT("Çift");
			Pairs.Value = FMath::Clamp(static_cast<float>(RackPairs.Num()) / FMath::Max(1, OpenPairs), 0.f, 1.f);
			Pairs.ValueText = FText::FromString(FString::Printf(TEXT("%d / %d"), RackPairs.Num(), OpenPairs));
			Pairs.Tone = RackPairs.Num() >= OpenPairs ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
			Out.Meters.Add(Pairs);
		}
	}

	// Never more than three: what the hand can do now, and how he gets up as long as there is room for it
	if (Shown.Phase != EOkeyPhase::Play)
	{
		if (AskHud(Me, Out))
		{
			return true;
		}
		Out.Controls.Add(FRYTactileHudControl(LMB, Shown.bCountOver ? INVTEXT("Yeni maç") : INVTEXT("Taşları dağıt"), Seated >= 2 && Now >= Shown.ReadyAt));
		Out.Controls.Add(FRYTactileHudControl(RMB, FText::FromString(FString::Printf(TEXT("Oyunu değiştir: %s"), GameKindName(1 - GetGameKind())))));
	}
	else
	{
		// What the left button does where he points now
		const bool bTurn = IsMyTurn();
		const bool bDraw = bTurn && Shown.bMustDraw;
		FText Does = INVTEXT("Taşı tut, sürükle");
		bool bLit = false;
		if (Held != RYOkey::Closed)
		{
			bLit = bTurn && !Shown.bMustDraw;
			Does = AimAt == EAim::Slot ? INVTEXT("Bırak: buraya diz") : !bLit ? INVTEXT("Bırak") : AimAt == EAim::OwnThrown ? INVTEXT("Bırak: taşı at") : AimAt == EAim::Middle && !Shown.bHundred ? INVTEXT("Bırak: bitir")
				: AimAt == EAim::Meld && Shown.bHundred ? INVTEXT("Bırak: taşı işle") : AimAt == EAim::Left && Held == Shown.Taken ? INVTEXT("Bırak: geri ver")
				: INVTEXT("Bırak");
		}
		else if (AimAt == EAim::Stock && bDraw)
		{
			Does = INVTEXT("Taş çek");
			bLit = true;
		}
		else if (AimAt == EAim::Left && bDraw)
		{
			Does = INVTEXT("Soldaki taşı al");
			bLit = true;
		}
		else if ((AimAt == EAim::OwnArea || AimAt == EAim::Meld) && CanOpen())
		{
			Does = Shown.Opened & Bit ? INVTEXT("Perleri indir") : INVTEXT("El aç");
			bLit = true;
		}
		Out.Controls.Add(FRYTactileHudControl(LMB, Does, bLit));
		if (bDraw && !bLit)
		{
			Out.Controls.Add(FRYTactileHudControl(INVTEXT("Mouse"), INVTEXT("Ortadaki ya da soldaki taşa git"), true));
		}
		else if (bTurn && !Shown.bMustDraw && !bLit)
		{
			Out.Controls.Add(FRYTactileHudControl(INVTEXT("Mouse"), CanOpen() ? INVTEXT("Istakanın önüne tıkla: aç") : INVTEXT("Atmak için sağ köşeye sürükle"), true));
		}
		Out.Controls.Add(FRYTactileHudControl(RMB, bNextPairs ? INVTEXT("Çift diz") : INVTEXT("Seri diz")));
	}
	if (Out.Controls.Num() < 3)
	{
		Out.Controls.Add(UpControl());
	}
	return true;
}
