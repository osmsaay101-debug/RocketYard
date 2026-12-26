// G-179: the match of a scoreboard, on the server, and what every machine shows of it (the bands on the arms, the line on the screen)

#include "Sports/SportsScoreboard.h"

#include "AI_And_Events/AI_GuardPatrol.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerState.h"
#include "Kismet/GameplayStatics.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Props/SportsBall.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Player/COMP_Avatar.h"
#include "Sports/SportsProps.h"
#include "UI/WBP_SportsHUD.h"

namespace SportsMatchLocal
{
	/** The guard is there when he is this near to his place (cm) */
	constexpr double RefereeNear = 900.0;
	/** ... and his whistle comes from him as long as he is this near to the field's middle */
	constexpr double RefereeHeard = 2600.0;
	/** Who stands this near sees the score on his screen though he does not play */
	constexpr double WatchRange = 2600.0;
}

// ---------------------------------------------------------------------------------------------------------------------
// Who and what (every machine)

double ASportsScoreboard::ServerNow() const
{
	const AGameStateBase* State = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	return State ? State->GetServerWorldTimeSeconds() : GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
}

ASportsBall* ASportsScoreboard::GetBall() const
{
	if (!KnownBall.IsValid())
	{
		const ESportsBallType Wanted = GetSport() == ERYSport::Football ? ESportsBallType::Football : ESportsBallType::Basketball;
		for (TActorIterator<ASportsBall> It(GetWorld()); It; ++It)
		{
			if (It->BallType == Wanted)
			{
				KnownBall = *It;
				break;
			}
		}
	}
	return KnownBall.Get();
}

const FRYMatchPlayer* ASportsScoreboard::FindPlayer(const APlayerState* Who) const
{
	return Who ? Match.Players.FindByPredicate([Who](const FRYMatchPlayer& P) { return P.Who == Who; }) : nullptr;
}

bool ASportsScoreboard::HasPlayer(const ACH_Prisoner* Prisoner) const
{
	return Prisoner && FindPlayer(Prisoner->GetPlayerState()) != nullptr;
}

int32 ASportsScoreboard::TeamOf(const ACH_Prisoner* Prisoner) const
{
	const FRYMatchPlayer* P = Prisoner ? FindPlayer(Prisoner->GetPlayerState()) : nullptr;
	return P ? P->Team : INDEX_NONE;
}

int32 ASportsScoreboard::CountTeam(int32 Team) const
{
	int32 N = 0;
	for (const FRYMatchPlayer& P : Match.Players)
	{
		N += P.Who && P.Team == Team ? 1 : 0;
	}
	return N;
}

float ASportsScoreboard::GetClock() const
{
	return Match.Phase == ERYMatchPhase::Playing ? FMath::Max(0.f, static_cast<float>(Match.EndsAt - ServerNow())) : Match.Left;
}

ASportsScoreboard* ASportsScoreboard::MatchOf(const ACH_Prisoner* Prisoner)
{
	if (Prisoner)
	{
		for (TActorIterator<ASportsScoreboard> It(Prisoner->GetWorld()); It; ++It)
		{
			if (It->IsRunning() && It->HasPlayer(Prisoner))
			{
				return *It;
			}
		}
	}
	return nullptr;
}

bool ASportsScoreboard::MayPlay(const ACH_Prisoner* Prisoner, const ASportsBall* Ball, bool bHands, FString* Why)
{
	const ASportsScoreboard* Board = Prisoner && Ball ? Find(Prisoner->GetWorld(), Ball->BallType == ESportsBallType::Football ? ERYSport::Football : ERYSport::Basketball) : nullptr;
	if (!Board || !Board->IsRunning() || Board->Match.Phase == ERYMatchPhase::Calling || Board->GetBall() != Ball)
	{
		return true;
	}
	auto No = [Why](const FString& Text)
	{
		if (Why)
		{
			*Why = Text;
		}
		return false;
	};
	const FRYMatchPlayer* Me = Board->FindPlayer(Prisoner->GetPlayerState());
	if (!Me)
	{
		return No(TEXT("Maç var, top oyunda."));
	}
	if (const double Out = Me->BackAt - Board->ServerNow(); Out > 0.0)
	{
		return No(FString::Printf(TEXT("Kırmızı kart gördün. %d saniye daha dışarıdasın."), FMath::CeilToInt(Out)));
	}
	if (Board->Match.Phase != ERYMatchPhase::Playing)
	{
		return No(TEXT("Düdüğü bekle."));
	}
	if (Board->Match.Turn != INDEX_NONE && Board->Match.Turn != Me->Team)
	{
		return No(TEXT("Top rakibin."));
	}
	if (bHands && Board->NeedsKeeper() && !Board->IsKeeperAt(Me->Team, Prisoner->GetActorLocation()))
	{
		return No(TEXT("Elle oynamak yok! Yalnızca kendi kalenin önünde."));
	}
	return true;
}

bool ASportsScoreboard::IsYardShut() const
{
	const AGS_IslandState* State = GetWorld()->GetGameState<AGS_IslandState>();
	return State && State->CurrentPhase == EDayPhase::Night && !State->bYardFree;
}

FString ASportsScoreboard::WhyNotStart() const
{
	if (Match.Phase == ERYMatchPhase::Over)
	{
		return TEXT("Maç yeni bitti, sonuç asılı.");
	}
	if (IsYardShut())
	{
		return TEXT("Bu gece bahçe yasak, maç yapılamaz.");
	}
	const ASportsScoreboard* Other = Find(GetWorld(), GetSport() == ERYSport::Football ? ERYSport::Basketball : ERYSport::Football);
	if (Other && Other->IsRunning())
	{
		return TEXT("Hakem öbür sahada maç yönetiyor.");
	}
	for (int32 Team = 0; Team < 2; ++Team)
	{
		if (const int32 Missing = Match.Setup.Size[Team] - CountTeam(Team); Missing > 0)
		{
			return FString::Printf(TEXT("%s takımda %d kişi eksik."), Team ? TEXT("Mavi") : TEXT("Kırmızı"), Missing);
		}
	}
	return FString();
}

// ---------------------------------------------------------------------------------------------------------------------
// The window's questions (server)

void ASportsScoreboard::ServerAsk(ACH_Prisoner* Prisoner, ERYMatchAsk Ask, uint8 Value)
{
	APlayerState* Who = Prisoner ? Prisoner->GetPlayerState() : nullptr;
	if (!HasAuthority() || !Who)
	{
		return;
	}
	if (Ask == ERYMatchAsk::Leave)
	{
		if (Match.Players.RemoveAll([Who](const FRYMatchPlayer& P) { return P.Who == Who; }) > 0)
		{
			Changed(); // TickMatch ends a match whose team is empty
		}
		return;
	}
	if (IsRunning())
	{
		if (Ask == ERYMatchAsk::Stop && HasPlayer(Prisoner))
		{
			End(2, ERYMatchNews::Cancelled);
		}
		return;
	}

	FRYMatchSetup New = Match.Setup;
	switch (Ask)
	{
	case ERYMatchAsk::Join:
	{
		const uint8 Team = Value ? 1 : 0;
		if (TeamOf(Prisoner) == Team)
		{
			return;
		}
		if (CountTeam(Team) >= New.Size[Team])
		{
			Tell(Prisoner, TEXT("Bu takım dolu."));
			return;
		}
		if (ASportsScoreboard* Other = Find(GetWorld(), GetSport() == ERYSport::Football ? ERYSport::Basketball : ERYSport::Football); Other && !Other->IsRunning())
		{
			Other->ServerAsk(Prisoner, ERYMatchAsk::Leave, 0); // one team at a time
		}
		Match.Players.RemoveAll([Who](const FRYMatchPlayer& P) { return P.Who == Who; });
		FRYMatchPlayer& P = Match.Players.AddDefaulted_GetRef();
		P.Who = Who;
		P.Team = Team;
		Changed();
		return;
	}
	case ERYMatchAsk::SizeRed:  New.Size[0] = Value; break;
	case ERYMatchAsk::SizeBlue: New.Size[1] = Value; break;
	case ERYMatchAsk::Style:    New.Style = static_cast<ERYMatchStyle>(Value); break;
	case ERYMatchAsk::Target:   New.Target = Value; break;
	case ERYMatchAsk::Minutes:  New.Minutes = Value; break;
	case ERYMatchAsk::Start:
		if (const FString Why = WhyNotStart(); !Why.IsEmpty())
		{
			Tell(Prisoner, *Why);
			return;
		}
		Begin(Prisoner);
		return;
	case ERYMatchAsk::ResetScore:
		Score[0] = Score[1] = 0;
		FreeScorer[0] = FreeScorer[1] = nullptr;
		ForceNetUpdate();
		return;
	default:
		return;
	}
	Match.Setup = FRYMatchCore::Clean(GetSport(), New, GetRow());
	for (int32 Team = 0; Team < 2; ++Team)
	{
		// A smaller team loses the last who came
		for (int32 i = Match.Players.Num() - 1; i >= 0 && CountTeam(Team) > Match.Setup.Size[Team]; --i)
		{
			if (Match.Players[i].Team == Team)
			{
				Match.Players.RemoveAt(i);
			}
		}
	}
	Changed();
}

void ASportsScoreboard::Changed()
{
	OnRep_Match();
	ForceNetUpdate();
}

void ASportsScoreboard::OnRep_Match()
{
	SetActorTickEnabled(true);
}

void ASportsScoreboard::Tell(const ACH_Prisoner* Prisoner, const TCHAR* Text) const
{
	if (APC_PrisonerController* PC = Prisoner ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(Text), ENotifySeverity::Warning);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Its course (server)

void ASportsScoreboard::Begin(ACH_Prisoner* By)
{
	FindField();
	Core.Begin(GetSport(), Match.Setup, GetRow());
	Score[0] = Score[1] = 0;
	FreeScorer[0] = FreeScorer[1] = nullptr;
	for (FRYMatchPlayer& P : Match.Players)
	{
		P.Points = P.Yellow = 0;
		P.BackAt = 0.0;
	}
	Match.Phase = ERYMatchPhase::Calling;
	Match.Turn = INDEX_NONE;
	Match.bTakeOut = false;
	Match.Winner = 2;
	Match.Left = Core.Length;
	Match.StartsAt = 0.0;
	bSuddenDeath = false;
	OutFor = KeptFor = 0.f;
	GoneFor.Reset();
	PhaseEnds = GetWorld()->GetTimeSeconds() + GetRow().RefereeWait;
	Referee = AAI_GuardPatrol::FindDormGuard(GetWorld());
	if (AAI_GuardPatrol* Guard = Referee.Get())
	{
		Guard->CallToReferee(this);
	}
	Multicast_News(ERYMatchNews::Called, INDEX_NONE, By->GetPlayerState(), 0);
	Changed();
}

bool ASportsScoreboard::HasReferee() const
{
	const AAI_GuardPatrol* Guard = Referee.Get();
	return Guard && Guard->IsRefereeing(this) && FVector::Dist2D(Guard->GetActorLocation(), Field.At.GetLocation()) < SportsMatchLocal::RefereeHeard;
}

void ASportsScoreboard::PlaceBall(const FVector& Spot)
{
	ASportsBall* Ball = GetBall();
	if (!Ball)
	{
		return;
	}
	if (ACH_Prisoner* Holder = Ball->GetHolder())
	{
		Ball->DropFrom(Holder);
	}
	Ball->PutOnSpot(Spot);
}

FString ASportsScoreboard::Debug_State() const
{
	return FString::Printf(TEXT("%s %d:%d ball %d referee %d"), *StaticEnum<ERYMatchPhase>()->GetNameStringByValue(static_cast<int64>(Match.Phase)), GetScore(0), GetScore(1), Match.Turn, HasReferee() ? 1 : 0);
}

void ASportsScoreboard::Kickoff()
{
	Match.Phase = ERYMatchPhase::Playing;
	Match.Turn = INDEX_NONE;
	Match.EndsAt = ServerNow() + Match.Left;
	PlaceBall(GetStartSpot());
	Whistle(true);
	Multicast_News(ERYMatchNews::Begins, INDEX_NONE, nullptr, 0);
	Changed();
}

void ASportsScoreboard::StopPlay(float Seconds, int32 NextTeam, const FVector& Spot)
{
	Match.Left = GetClock();
	Match.Phase = ERYMatchPhase::Stopped;
	Match.Turn = static_cast<int8>(NextTeam);
	Match.bTakeOut = false;
	NextTurn = NextTeam;
	NextSpot = Spot;
	OutFor = KeptFor = 0.f;
	PhaseEnds = GetWorld()->GetTimeSeconds() + Seconds;
	Changed();
}

void ASportsScoreboard::Resume()
{
	Match.Phase = ERYMatchPhase::Playing;
	Match.EndsAt = ServerNow() + Match.Left;
	Match.Turn = static_cast<int8>(NextTurn);
	TurnEnds = GetWorld()->GetTimeSeconds() + GetRow().TurnSeconds;
	if (NextTurn != INDEX_NONE)
	{
		Core.Give(NextTurn);
	}
	PlaceBall(NextSpot);
	Whistle(false);
	Multicast_News(ERYMatchNews::GoesOn, Match.Turn, nullptr, 0);
	Changed();
}

void ASportsScoreboard::End(int32 Winner, ERYMatchNews News)
{
	Match.Left = GetClock();
	Match.Phase = ERYMatchPhase::Over;
	Match.Turn = INDEX_NONE;
	Match.bTakeOut = false;
	Match.Winner = static_cast<uint8>(Winner);
	PhaseEnds = GetWorld()->GetTimeSeconds() + (News == ERYMatchNews::Cancelled ? 2.5f : GetRow().ResultSeconds);
	Whistle(true);
	Multicast_News(News, static_cast<int8>(Winner), nullptr, 0);
	if (Winner < 2 && News == ERYMatchNews::Ends)
	{
		UE_LOG(LogTemp, Log, TEXT("G-179: match over, %d : %d"), Score[0], Score[1]);
	}
	Changed();
}

void ASportsScoreboard::TickMatch(float DeltaSeconds)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const FSportsMatchRow& Row = GetRow();
	ASportsBall* Ball = GetBall();

	if (!Field.bKnown)
	{
		FindField();
	}
	if (Ball)
	{
		WatchBall(Ball, DeltaSeconds);
	}
	DropGone(DeltaSeconds);

	if (IsRunning())
	{
		if (IsYardShut())
		{
			End(2, ERYMatchNews::Cancelled);
			return;
		}
		const int32 Red = CountTeam(0), Blue = CountTeam(1);
		if (Red == 0 || (Blue == 0 && !Core.IsAlone()))
		{
			// One side has gone: the other one has won, if it is still there
			End(Red > 0 ? 0 : Blue > 0 ? 1 : 2, Red + Blue > 0 ? ERYMatchNews::Ends : ERYMatchNews::Cancelled);
			return;
		}
	}

	switch (Match.Phase)
	{
	case ERYMatchPhase::Calling:
	{
		FVector Stand, Look;
		GetRefereePlace(Stand, Look);
		const AAI_GuardPatrol* Guard = Referee.Get();
		const bool bHere = Guard && Guard->IsRefereeing(this) && FVector::Dist2D(Guard->GetActorLocation(), Stand) < SportsMatchLocal::RefereeNear;
		if (bHere || !Guard || Now >= PhaseEnds)
		{
			Match.Phase = ERYMatchPhase::Countdown;
			Match.StartsAt = ServerNow() + Row.CountdownSeconds;
			PhaseEnds = Now + Row.CountdownSeconds;
			PlaceBall(GetStartSpot());
			Changed();
		}
		break;
	}
	case ERYMatchPhase::Countdown:
		if (Now >= PhaseEnds)
		{
			Kickoff();
		}
		break;
	case ERYMatchPhase::Stopped:
		if (Now >= PhaseEnds)
		{
			Resume();
		}
		break;
	case ERYMatchPhase::Playing:
	{
		if (Match.Turn != INDEX_NONE && Now >= TurnEnds)
		{
			Match.Turn = INDEX_NONE; // they let it lie
			Changed();
		}
		if (Ball)
		{
			CheckHands(Ball, DeltaSeconds);
			CheckOut(Ball, DeltaSeconds);
		}
		if (Match.Phase != ERYMatchPhase::Playing || GetClock() > 0.f)
		{
			break;
		}
		int32 Winner = 2;
		if (Core.IsDecided(true, Winner))
		{
			End(Winner, ERYMatchNews::Ends);
		}
		else if (!bSuddenDeath)
		{
			bSuddenDeath = true;
			Whistle(false);
			Multicast_News(ERYMatchNews::GoldenNext, INDEX_NONE, nullptr, 0);
		}
		break;
	}
	case ERYMatchPhase::Over:
		if (Now >= PhaseEnds)
		{
			Match.Phase = ERYMatchPhase::Gathering;
			Match.Players.Reset();
			Referee.Reset();
			Changed();
		}
		break;
	default:
		break;
	}
}

void ASportsScoreboard::DropGone(float DeltaSeconds)
{
	const FSportsMatchRow& Row = GetRow();
	const int32 Before = Match.Players.Num();
	Match.Players.RemoveAll([this, &Row, DeltaSeconds](const FRYMatchPlayer& P)
	{
		if (!IsValid(P.Who))
		{
			return true;
		}
		const APawn* Body = P.Who->GetPawn();
		float& Gone = GoneFor.FindOrAdd(P.Who.Get());
		Gone = Body && FVector::Dist2D(Body->GetActorLocation(), GetActorLocation()) < Row.GoneRange ? 0.f : Gone + DeltaSeconds;
		return Gone > Row.GoneSeconds;
	});
	if (Match.Players.Num() != Before)
	{
		Changed();
	}
}

void ASportsScoreboard::NotePlayed(const ACH_Prisoner* Prisoner, const ASportsBall* Ball)
{
	ASportsScoreboard* Board = MatchOf(Prisoner);
	if (Board && Board->HasAuthority() && Board->GetBall() == Ball && Board->Match.Phase == ERYMatchPhase::Playing && Board->Match.Turn != INDEX_NONE)
	{
		Board->Match.Turn = INDEX_NONE;
		Board->Changed();
	}
}

bool ASportsScoreboard::AreOpponents(const ACH_Prisoner* A, const ACH_Prisoner* B) const
{
	const int32 First = TeamOf(A), Second = TeamOf(B);
	return First != INDEX_NONE && Second != INDEX_NONE && First != Second;
}

void ASportsScoreboard::NoteBlock(ACH_Prisoner* By)
{
	Multicast_News(ERYMatchNews::Block, static_cast<int8>(TeamOf(By)), By->GetPlayerState(), 0);
}

void ASportsScoreboard::NoteSteal(ACH_Prisoner* By)
{
	Multicast_News(ERYMatchNews::Steal, static_cast<int8>(TeamOf(By)), By->GetPlayerState(), 0);
}

void ASportsScoreboard::NoteShove(const ACH_Prisoner* By, const ACH_Prisoner* Hit)
{
	ASportsScoreboard* Board = MatchOf(By);
	if (!Board || !Board->HasAuthority() || !Board->HasPlayer(Hit) || Board->TeamOf(By) == Board->TeamOf(Hit) || Board->Match.Phase != ERYMatchPhase::Playing)
	{
		return;
	}
	FRYMatchPlayer* Bad = Board->Match.Players.FindByPredicate([By](const FRYMatchPlayer& P) { return P.Who == By->GetPlayerState(); });
	const int32 Team = Bad->Team;
	const bool bRed = ++Bad->Yellow >= 2;
	const uint8 Yellow = Bad->Yellow;
	if (bRed)
	{
		Bad->Yellow = 0;
		Bad->BackAt = Board->ServerNow() + Board->GetRow().RedCardSeconds;
	}
	FVector Spot;
	const bool bPenalty = Board->JudgeFoul(Hit->GetActorLocation(), Team, Spot);
	Board->Whistle(true);
	Board->SignalReferee(static_cast<uint8>(bRed ? EGuardAct::RedCard : EGuardAct::YellowCard), 2.4f);
	Board->Multicast_News(bRed ? ERYMatchNews::RedCard : bPenalty ? ERYMatchNews::Penalty : ERYMatchNews::Foul, static_cast<int8>(Team), By->GetPlayerState(), Yellow);
	Board->StopPlay(Board->GetRow().FoulStop, 1 - Team, Spot);
}

void ASportsScoreboard::CheckOut(ASportsBall* Ball, float DeltaSeconds)
{
	const FVector P = Field.At.InverseTransformPosition(Ball->GetActorLocation());
	const double Margin = GetRow().OutMargin;
	const bool bOut = Field.bKnown && (FMath::Abs(P.X) > Field.Half.X + Margin || FMath::Abs(P.Y) > Field.Half.Y + Margin);
	OutFor = bOut ? OutFor + DeltaSeconds : 0.f;
	if (OutFor < GetRow().OutSeconds)
	{
		return;
	}
	const int32 Last = TeamOf(Ball->GetLastBy());
	int32 Next = INDEX_NONE;
	FVector Spot = GetStartSpot();
	JudgeOut(Ball->GetActorLocation(), Last, Next, Spot);
	Whistle(false);
	Multicast_News(ERYMatchNews::Out, static_cast<int8>(Next), nullptr, 0);
	StopPlay(GetRow().FoulStop * 0.6f, Next, Spot);
}

void ASportsScoreboard::CheckHands(ASportsBall* Ball, float DeltaSeconds)
{
	ACH_Prisoner* Holder = Ball->GetHolder();
	if (!NeedsKeeper() || !Holder)
	{
		KeptFor = 0.f;
		return;
	}
	const int32 Team = TeamOf(Holder);
	KeptFor += DeltaSeconds;
	if (Team == INDEX_NONE || !IsKeeperAt(Team, Holder->GetActorLocation()))
	{
		Tell(Holder, TEXT("Topla kalenden çıkamazsın!"));
		Ball->DropFrom(Holder);
	}
	else if (KeptFor > GetRow().KeeperSeconds)
	{
		Ball->DropFrom(Holder);
		Multicast_News(ERYMatchNews::KeeperTooLong, static_cast<int8>(Team), Holder->GetPlayerState(), 0);
	}
}

void ASportsScoreboard::CountFree(int32 Team, int32 Points)
{
	Score[Team] = static_cast<uint8>(FMath::Min<int32>(Score[Team] + Points, 99));
	OnRep_Score();
	ForceNetUpdate();
}

void ASportsScoreboard::Scored(ERYMatchNews News, int32 Team, const ACH_Prisoner* Who, int32 Points, int32 Next)
{
	for (int32 i = 0; i < 2; ++i)
	{
		Score[i] = static_cast<uint8>(FMath::Min(Core.Score[i], 99));
	}
	OnRep_Score();
	APlayerState* Name = Who ? Who->GetPlayerState() : nullptr;
	if (FRYMatchPlayer* P = Match.Players.FindByPredicate([Name](const FRYMatchPlayer& Q) { return Name && Q.Who == Name; }); P && P->Team == Team)
	{
		P->Points = static_cast<uint8>(FMath::Min(P->Points + Points, 255));
	}
	Multicast_News(News, static_cast<int8>(Team), Name, static_cast<uint8>(Points));
	const ASportsBall* Ball = GetBall(); // G-188
	if (const ACH_Prisoner* Helper = Ball ? Ball->GetAssist(Who) : nullptr; Helper && TeamOf(Helper) == Team && TeamOf(Who) == Team)
	{
		Multicast_News(ERYMatchNews::Assist, static_cast<int8>(Team), Helper->GetPlayerState(), 0);
	}
	int32 Winner = 2;
	if (Core.IsDecided(bSuddenDeath, Winner))
	{
		End(Winner, ERYMatchNews::Ends);
		return;
	}
	Whistle(false);
	SignalReferee(static_cast<uint8>(EGuardAct::Point), 1.8f);
	StopPlay(GetRow().ScoreStop, Next, GetStartSpot());
}

// ---------------------------------------------------------------------------------------------------------------------
// The guard

void ASportsScoreboard::GetRefereePlace(FVector& OutStand, FVector& OutLook) const
{
	const ASportsBall* Ball = GetBall();
	OutLook = Ball ? Ball->GetActorLocation() : Field.At.GetLocation();
	const FVector P = Field.At.InverseTransformPosition(OutLook);
	// Just inside the line on the board's side, as far along as the ball, but never before a goal
	OutStand = Field.At.TransformPosition(FVector(Field.Half.X - 60.0, FMath::Clamp(P.Y * 0.8, -0.72 * Field.Half.Y, 0.72 * Field.Half.Y), 0.0));
	if (P.X > Field.Half.X - 260.0) // out of the way of whoever comes along that line
	{
		OutStand += Field.At.GetUnitAxis(EAxis::X) * 90.0;
	}
}

void ASportsScoreboard::Whistle(bool bLong)
{
	const bool bHere = HasReferee();
	Multicast_Whistle(bLong, bHere ? Referee->GetActorLocation() + FVector(0.0, 0.0, 60.0) : GetActorLocation() + FVector(0.0, 0.0, 200.0));
	if (bHere)
	{
		SignalReferee(static_cast<uint8>(EGuardAct::Whistle), 2.f);
	}
}

void ASportsScoreboard::SignalReferee(uint8 Act, float Seconds)
{
	if (HasReferee())
	{
		Referee->Signal(static_cast<EGuardAct>(Act), Seconds);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// What everybody sees and hears

void ASportsScoreboard::Multicast_Whistle_Implementation(bool bLong, FVector_NetQuantize Where)
{
	if (GetNetMode() != NM_DedicatedServer)
	{
		UGameplayStatics::PlaySoundAtLocation(this, bLong ? LongWhistle : ShortWhistle, Where, 0.8f, FMath::FRandRange(0.97f, 1.03f), 0.f, LoudAttenuation);
	}
}

void ASportsScoreboard::Multicast_News_Implementation(ERYMatchNews News, int8 Team, APlayerState* Who, uint8 Number)
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	if (News == ERYMatchNews::Goal || News == ERYMatchNews::Basket || News == ERYMatchNews::Dunk || (News == ERYMatchNews::Ends && Team < 2))
	{
		UGameplayStatics::PlaySoundAtLocation(this, CheerSound, GetCheerSpot(Team) + FVector(0.0, 0.0, 150.0), News == ERYMatchNews::Basket ? 0.7f : 1.f, 1.f, 0.f, LoudAttenuation);
	}
	SetActorTickEnabled(true);
	TickScreen();
	if (Screen)
	{
		Screen->Add(News, Team, Who, Number);
	}
}

void ASportsScoreboard::TickScreen()
{
	APlayerController* PC = GetNetMode() == NM_DedicatedServer || !GetWorld()->IsGameWorld() ? nullptr : GetWorld()->GetFirstPlayerController();
	const ACH_Prisoner* Me = PC && PC->IsLocalController() ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	const bool bShow = Me && Match.Phase != ERYMatchPhase::Gathering
		&& (HasPlayer(Me) || FVector::Dist2D(Me->GetActorLocation(), Field.At.GetLocation()) < SportsMatchLocal::WatchRange);
	if (bShow && !Screen)
	{
		Screen = CreateWidget<UWBP_SportsHUD>(PC, UWBP_SportsHUD::StaticClass());
		if (Screen)
		{
			Screen->Board = this;
			Screen->AddToViewport(2);
		}
	}
	else if (!bShow && Screen)
	{
		Screen->RemoveFromParent();
		Screen = nullptr;
	}
}

FTransform ASportsScoreboard::GetBandPlace(const ACH_Prisoner* Who)
{
	FTransform Place = RYSportsProps::Band;
	if (const UCOMP_Avatar* Avatar = UCOMP_Avatar::Of(Who->GetMesh()))
	{
		const float Weight = Avatar->GetLook().Shape(ERYAvatarShape::Weight);
		const double Thick = 1.0 + 0.12 * Avatar->GetLook().Shape(ERYAvatarShape::Bulk) + (Weight > 0.f ? 0.10 : 0.06) * Weight;
		Place.SetScale3D(Place.GetScale3D() * FVector(Thick, Thick, 1.0));
	}
	return Place;
}

void ASportsScoreboard::RemoveBands()
{
	for (const FBands& B : Bands)
	{
		for (const TWeakObjectPtr<UStaticMeshComponent>& Arm : B.Arms)
		{
			if (Arm.IsValid())
			{
				Arm->DestroyComponent();
			}
		}
	}
	Bands.Reset();
}

void ASportsScoreboard::TickBands()
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const bool bOn = Match.Phase != ERYMatchPhase::Gathering;
	auto Still = [this, bOn](const FBands& B)
	{
		const FRYMatchPlayer* P = B.Who.IsValid() ? FindPlayer(B.Who->GetPlayerState()) : nullptr;
		return bOn && P && P->Team == B.Team && B.Arms[0].IsValid();
	};
	for (int32 i = Bands.Num() - 1; i >= 0; --i)
	{
		if (!Still(Bands[i]))
		{
			for (const TWeakObjectPtr<UStaticMeshComponent>& Arm : Bands[i].Arms)
			{
				if (Arm.IsValid())
				{
					Arm->DestroyComponent();
				}
			}
			Bands.RemoveAt(i);
		}
	}
	if (!bOn)
	{
		return;
	}
	for (const FRYMatchPlayer& P : Match.Players)
	{
		ACH_Prisoner* Who = P.Who ? Cast<ACH_Prisoner>(P.Who->GetPawn()) : nullptr;
		if (!Who || !Who->GetMesh() || !BandMeshes[P.Team & 1] || Bands.ContainsByPredicate([Who](const FBands& B) { return B.Who == Who; }))
		{
			continue;
		}
		FBands& New = Bands.AddDefaulted_GetRef();
		New.Who = Who;
		New.Team = P.Team;
		for (int32 Arm = 0; Arm < 2; ++Arm)
		{
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Who);
			C->SetStaticMesh(BandMeshes[P.Team & 1]);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCanEverAffectNavigation(false);
			C->SetupAttachment(Who->GetMesh(), Arm ? TEXT("RightArm") : TEXT("LeftArm"));
			C->RegisterComponent();
			C->SetRelativeTransform(GetBandPlace(Who));
			New.Arms[Arm] = C;
		}
	}
	for (const FBands& B : Bands)
	{
		const bool bNotForHim = B.Who.IsValid() && !B.Who->IsThirdPerson();
		for (const TWeakObjectPtr<UStaticMeshComponent>& Arm : B.Arms)
		{
			if (Arm.IsValid() && Arm->bOwnerNoSee != bNotForHim)
			{
				Arm->SetOwnerNoSee(bNotForHim);
			}
		}
	}
}
