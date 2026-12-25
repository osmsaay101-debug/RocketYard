#include "Player/COMP_SeaJunk.h"

#include "AI_And_Events/AI_GuardPatrol.h"
#include "Animation/RYCharacterAnimInstance.h"
#include "Blueprint/UserWidget.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/RYAvatarTypes.h"
#include "Core/RYUseKeys.h"
#include "Engine/HitResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/PackageName.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Avatar.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_Smoking.h"
#include "Tactile/RYTactileFX.h"
#include "UI/WBP_JunkView.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/OddityLocal.h"
#include "WorkStations/SeaCatch.h"

namespace JunkLocal
{
	// ---- where the worn models sit (cm): in the rest pose of SK_Av_Body, in its mesh's own space (+Y = his front, +X = his left, 0 = the ground).
	// The same places as WORN in Tools/Blender/build_sea_junk_g165.py. The models look along +X
	const FVector HeadAt(3.3, 0.0, 145.5);
	const FVector WaistAt(3.3, -6.2, 74.0);
	const FVector LeftFootAt(20.2, -2.0, -0.4);
	const FVector RightFootAt(-13.5, -2.0, -0.4);
	/** The hinge of the teeth, behind the left calf; they bite forwards */
	const FVector BittenAt(20.0, -21.0, 34.0);

	// ---- numbers of the rules
	constexpr double AloneAfter = 20.0;      // so long he needs a friend to get it off (s)
	constexpr float StinkSeconds = 30.f;     // the sock rubs off
	constexpr double SootSeconds = 25.0, SootEyesSeconds = 8.0;
	constexpr float BittenPace = 0.6f, OneBootPace = 0.8f, TwoBootsPace = 1.25f;
	constexpr float DeepVoice = -5.5f;       // semitones, in the helmet
	constexpr double TeethStunned = 4.0;
	constexpr int32 JumpsForTeeth = 3, SwingsForTeeth = 4;
	constexpr float SwingDegrees = 35.f;     // a turn of the view of less than this is no shaking
	constexpr double SwingWithin = 0.8;      // ... and the next one has to follow within this (s)
	constexpr double CoughEvery = 5.0;
	constexpr double SmellReach = 200.0;     // of somebody who only smells of it (cm)
	constexpr double PullReach = 240.0, PullLook = 0.86; // cosine of the angle to the middle of the view
	constexpr double BumpReach = 105.0, BumpSpeed = 90.0;
	constexpr double FlightSeconds = 0.6;
	constexpr int32 NumFlies = 4;
	constexpr int32 MostLying = 24;          // so many pieces of junk lie about, then the oldest go
	constexpr double BootsHintSeconds = 8.0;

	/** Everybody who wears something a friend can pull off, in every world of this process */
	TArray<TWeakObjectPtr<UCOMP_SeaJunk>> Wearers;

	UStaticMesh* Model(const TCHAR* Name)
	{
		const FString Path = FString::Printf(TEXT("/Game/Art/Fishing/Junk/%s"), Name);
		return FPackageName::DoesPackageExist(Path) ? LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s.%s"), *Path, Name)) : nullptr;
	}

	void SetUp(UStaticMeshComponent* C, UStaticMesh* Mesh)
	{
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		C->SetCastShadow(false);
		C->SetUsingAbsoluteScale(true);
		C->SetCullDistance(6000.f);
	}

	/** How he is black in the face: hardly anything of his own colour is left */
	FLinearColor Black(const FLinearColor& Skin)
	{
		return FLinearColor(Skin.R * 0.05f + 0.004f, Skin.G * 0.05f + 0.004f, Skin.B * 0.05f + 0.004f, Skin.A);
	}

	ECaveOddity KindOf(ESeaCatchType Type)
	{
		switch (Type)
		{
		case ESeaCatchType::SeaMine:     return ECaveOddity::SeaMine;
		case ESeaCatchType::Undies:      return ECaveOddity::Undies;
		case ESeaCatchType::Sock:        return ECaveOddity::Sock;
		case ESeaCatchType::Dentures:    return ECaveOddity::Dentures;
		case ESeaCatchType::DiverHelmet: return ECaveOddity::DiverHelmet;
		case ESeaCatchType::SwimRing:    return ECaveOddity::SwimRing;
		case ESeaCatchType::YellowBoot:  return ECaveOddity::YellowBoot;
		default:                         return ECaveOddity::Soap;
		}
	}
}

const UCOMP_SeaJunk::FPiece UCOMP_SeaJunk::Pieces[] = {
	{ OnUndies, TEXT("SM_Junk_UndiesFace"), TEXT("Head"), JunkLocal::HeadAt, 1.0, true },
	{ OnHelmet, TEXT("SM_Junk_Helmet"), TEXT("Head"), JunkLocal::HeadAt, 1.0, true },
	{ OnRing, TEXT("SM_Junk_Ring"), TEXT("Hips"), JunkLocal::WaistAt, 1.0, false },
	{ OnBootLeft, TEXT("SM_Junk_Boot"), TEXT("LeftFoot"), JunkLocal::LeftFootAt, 1.0, true },
	{ OnBootRight, TEXT("SM_Junk_Boot"), TEXT("RightFoot"), JunkLocal::RightFootAt, -1.0, true },
	{ OnBitten, TEXT("SM_Junk_Dentures_Upper"), TEXT("LeftLeg"), JunkLocal::BittenAt, 1.0, true },
	{ OnBitten, TEXT("SM_Junk_Dentures_Lower"), TEXT("LeftLeg"), JunkLocal::BittenAt, 1.0, true } };
const int32 UCOMP_SeaJunk::NumPieces = UE_ARRAY_COUNT(UCOMP_SeaJunk::Pieces);

UCOMP_SeaJunk::UCOMP_SeaJunk()
{
	SetIsReplicatedByDefault(true);
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false; // only while something is on him
}

void UCOMP_SeaJunk::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_SeaJunk, Flags);
}

ACH_Prisoner* UCOMP_SeaJunk::Prisoner() const { return Cast<ACH_Prisoner>(GetOwner()); }

double UCOMP_SeaJunk::Now() const { return GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0; }

UCOMP_SeaJunk* UCOMP_SeaJunk::Of(const ACH_Prisoner* Who) { return IsValid(Who) ? Who->GetSeaJunk() : nullptr; }

void UCOMP_SeaJunk::OnRep_Flags() { Apply(); }

void UCOMP_SeaJunk::ChangeFlags(uint16 NewFlags)
{
	if (NewFlags != Flags)
	{
		Flags = NewFlags;
		Apply();
		GetOwner()->ForceNetUpdate();
	}
}

void UCOMP_SeaJunk::EndPlay(const EEndPlayReason::Type Reason)
{
	const ACH_Prisoner* P = Prisoner();
	const uint16 Had = Flags;
	Flags = 0;
	Apply();
	if (View)
	{
		View->RemoveFromParent();
		View = nullptr;
	}
	UWorld* World = GetWorld();
	if (P && P->HasAuthority() && Reason == EEndPlayReason::Destroyed && World && !World->bIsTearingDown)
	{
		// He leaves the game: what he wore stays behind
		struct FThing { uint16 On; ECaveOddity Kind; };
		const FThing Things[] = { { OnUndies, ECaveOddity::Undies }, { OnHelmet, ECaveOddity::DiverHelmet }, { OnRing, ECaveOddity::SwimRing },
			{ OnBootLeft, ECaveOddity::YellowBoot }, { OnBootRight, ECaveOddity::YellowBoot }, { OnBitten, ECaveOddity::Dentures } };
		for (const FThing& Thing : Things)
		{
			if ((Had & Thing.On) != 0)
			{
				ACaveOddity::Pop(World, ACaveOddity::JunkRow(Thing.Kind), P->GetActorLocation() + FVector(FMath::FRandRange(-20.0, 20.0), FMath::FRandRange(-20.0, 20.0), 20.0), FVector(0.0, 0.0, 120.0));
			}
		}
	}
	Super::EndPlay(Reason);
}

// =====================================================================================================================
// Server: onto him
// =====================================================================================================================

void UCOMP_SeaJunk::Land(ESeaCatchType Type, ACH_Prisoner& Angler, const FVector& From, const FVector& Ashore, const FVector& Sea, float WaterZ)
{
	using namespace JunkLocal;
	UWorld* World = Angler.GetWorld();
	if (!World || !Angler.HasAuthority() || !FRYSeaCatch::IsJunk(Type))
	{
		return;
	}
	const ECaveOddity Kind = KindOf(Type);
	const FName Row = FRYSeaCatch::Get(Type).JunkRow.IsNone() ? ACaveOddity::JunkRow(Kind) : FRYSeaCatch::Get(Type).JunkRow;
	const UCOMP_SeaJunk* On = Of(&Angler);
	const bool bFliesOn = (Kind == ECaveOddity::Undies || Kind == ECaveOddity::DiverHelmet || Kind == ECaveOddity::SwimRing) && On && On->CanTake(Kind);
	const FVector To = bFliesOn ? Angler.GetActorLocation() + FVector(0.0, 0.0, Kind == ECaveOddity::SwimRing ? 40.0 : 65.0) : Ashore + FVector(0.0, 0.0, 15.0);
	const FVector Toss = (To - From) / FlightSeconds + FVector(0.0, 0.0, 0.5 * 980.0 * FlightSeconds);
	ACaveOddity* Thing = ACaveOddity::Pop(World, Row, From, Toss);
	if (!Thing)
	{
		return;
	}
	Thing->NewSafeSpot(Ashore + FVector(0.0, 0.0, 15.0), false); // should it miss the land after all
	ACaveOddity::TidyJunk(World, MostLying);
	if (bFliesOn)
	{
		Thing->FlyOnto(&Angler); // PutOn tells him what it is
		return;
	}
	switch (Kind)
	{
	case ECaveOddity::Soap:        OddLocal::Tell(&Angler, TEXT("Sabun çıktı! Aman üstüne basma.")); break;
	case ECaveOddity::SeaMine:     OddLocal::Tell(&Angler, TEXT("MAYIN! Tik tak... Hemen denize fırlat!"), ENotifySeverity::Danger); break;
	case ECaveOddity::Sock:        OddLocal::Tell(&Angler, TEXT("Kokmuş çorap! Öğğ, bunu kim giydi?"), ENotifySeverity::Warning); break;
	case ECaveOddity::Dentures:    OddLocal::Tell(&Angler, TEXT("Takma diş! Hem de aç..."), ENotifySeverity::Warning); break;
	case ECaveOddity::YellowBoot:  OddLocal::Tell(&Angler, TEXT("Sarı çizme! Al ve [SOL TIK] ile giy.")); break;
	case ECaveOddity::Undies:      OddLocal::Tell(&Angler, TEXT("Bir dev don daha! Bu yere düştü.")); break;
	case ECaveOddity::DiverHelmet: OddLocal::Tell(&Angler, TEXT("Dalgıç başlığı! Kafan dolu, yere düştü.")); break;
	case ECaveOddity::SwimRing:    OddLocal::Tell(&Angler, TEXT("Bir can simidi daha! Bu yere düştü.")); break;
	default: break;
	}
}

bool UCOMP_SeaJunk::CanTake(ECaveOddity Kind) const
{
	const ACH_Prisoner* P = Prisoner();
	if (!P || P->IsSeated() || P->IsAdminFlying())
	{
		return false;
	}
	switch (Kind)
	{
	case ECaveOddity::Undies:
	case ECaveOddity::DiverHelmet: return !Has(OnHead);
	case ECaveOddity::SwimRing:    return !Has(OnRing);
	case ECaveOddity::YellowBoot:  return (Flags & OnBoots) != OnBoots;
	case ECaveOddity::Dentures:    return !Has(OnBitten);
	default:                       return false;
	}
}

bool UCOMP_SeaJunk::PutOn(ECaveOddity Kind, const ACH_Prisoner* By)
{
	ACH_Prisoner* P = Prisoner();
	if (!P || !P->HasAuthority() || !CanTake(Kind))
	{
		return false;
	}
	const FString Off = RYUseKeys::Tag(RYUseKeys::DropKey());
	uint16 New = Flags;
	switch (Kind)
	{
	case ECaveOddity::Undies:
		New = (New | OnUndies) & ~OnHeadLoose;
		HeadSince = Now();
		OddLocal::Tell(P, TEXT("Suratında dev bir don var! Biri çeksin."), ENotifySeverity::Warning);
		break;
	case ECaveOddity::DiverHelmet:
		New = (New | OnHelmet) & ~OnHeadLoose;
		HeadSince = Now();
		NextVoice = 0.0;
		OddLocal::Tell(P, TEXT("Kafan dalgıç başlığına sıkıştı! Biri çeksin."), ENotifySeverity::Warning);
		break;
	case ECaveOddity::SwimRing:
		New = (New | OnRing) & ~OnRingLoose;
		RingSince = Now();
		OddLocal::Tell(P, TEXT("Can simidi beline geçti: çarptığın uçar!"), ENotifySeverity::Success);
		break;
	case ECaveOddity::YellowBoot:
		if (Has(OnBootLeft))
		{
			New |= OnBootRight;
			OddLocal::Tell(P, FString::Printf(TEXT("Çift oldu, rüzgâr gibisin! (%s çıkarır)"), *Off), ENotifySeverity::Success);
		}
		else
		{
			New |= OnBootLeft;
			OddLocal::Tell(P, FString::Printf(TEXT("Tek çizmeyle topallıyorsun. Eşini bul! (%s çıkarır)"), *Off));
		}
		break;
	default:
		return false;
	}
	ChangeFlags(New);
	Multicast_Fx(Kind == ECaveOddity::DiverHelmet ? ERYJunkFx::Clonk : ERYJunkFx::StickOn);
	if (By && By != P)
	{
		OddLocal::Tell(By, TEXT("Tam oturdu!"), ENotifySeverity::Success);
	}
	return true;
}

bool UCOMP_SeaJunk::Bite(double QuietAt)
{
	const ACH_Prisoner* P = Prisoner();
	if (!P || !P->HasAuthority() || !CanTake(ECaveOddity::Dentures))
	{
		return false;
	}
	TeethQuietAt = QuietAt;
	Jumps = Swings = 0;
	Swing = LastSwing = 0.f;
	LastYaw = static_cast<float>((P->GetController() ? P->GetControlRotation() : P->GetActorRotation()).Yaw);
	ChangeFlags(Flags | OnBitten);
	Multicast_Fx(ERYJunkFx::Bite);
	OddLocal::Tell(P, TEXT("Takma diş paçanı kaptı! 3 kere zıpla ya da sağa sola sallan."), ENotifySeverity::Warning);
	return true;
}

void UCOMP_SeaJunk::StinkUp(float Seconds)
{
	if (GetOwner()->HasAuthority())
	{
		StinkUntil = FMath::Max(StinkUntil, Now() + Seconds);
		ChangeFlags(Flags | OnStink);
	}
}

void UCOMP_SeaJunk::CoughNow()
{
	const ACH_Prisoner* P = Prisoner();
	if (P && P->HasAuthority() && Now() >= NextCough && !P->IsTased() && !P->IsAdminFlying() && P->GetSmokingComponent())
	{
		NextCough = Now() + JunkLocal::CoughEvery + FMath::FRandRange(0.0, 1.5);
		P->GetSmokingComponent()->Cough();
	}
}

void UCOMP_SeaJunk::Blacken()
{
	const ACH_Prisoner* P = Prisoner();
	if (P && P->HasAuthority() && !P->IsAdminFlying())
	{
		SootUntil = Now() + JunkLocal::SootSeconds;
		SootEyesUntil = Now() + JunkLocal::SootEyesSeconds;
		ChangeFlags(Flags | OnSoot | OnSootEyes);
	}
}

bool UCOMP_SeaJunk::Fling(const FVector& Velocity, float Seconds, const TCHAR* Words)
{
	ACH_Prisoner* P = Prisoner();
	if (!P || !P->HasAuthority() || P->IsSeated() || P->IsTased() || P->IsAdminFlying())
	{
		return false;
	}
	ACaveOddity::KnockFrom(P);
	if (!P->HasAdminCheat(EAdminCheat::TaserImmunity))
	{
		P->StartKnockdown(Seconds); // takes his speed away: before the push
		P->bFlung = true;
	}
	P->LaunchCharacter(Velocity, true, true);
	OddLocal::Tell(P, Words, ENotifySeverity::Warning);
	return true;
}

// =====================================================================================================================
// Server: off him
// =====================================================================================================================

void UCOMP_SeaJunk::TakeOff(uint16 What, ACH_Prisoner* To)
{
	using namespace JunkLocal;
	ACH_Prisoner* P = Prisoner();
	if (!P || !Has(What))
	{
		return;
	}
	const ECaveOddity Kind = What == OnUndies ? ECaveOddity::Undies : What == OnHelmet ? ECaveOddity::DiverHelmet : What == OnRing ? ECaveOddity::SwimRing
		: What == OnBitten ? ECaveOddity::Dentures : ECaveOddity::YellowBoot;
	uint16 New = Flags & ~What;
	New &= (What & OnHead) != 0 ? ~OnHeadLoose : ~0;
	New &= What == OnRing ? ~OnRingLoose : ~0;
	const FVector From = PlaceOf(What);
	ChangeFlags(New);
	Multicast_Fx(What == OnHelmet ? ERYJunkFx::PopOff : ERYJunkFx::RipOff);
	if (What == OnHelmet && P->GetStashComponent()->VoicePitchSemitones < 0.f)
	{
		P->GetStashComponent()->ApplyVoicePitchEffect(0.f, 0.f); // his own voice again
	}

	const FName Row = ACaveOddity::JunkRow(Kind);
	ACaveOddity* Thing = nullptr;
	if (To)
	{
		Thing = ACaveOddity::PopInHands(To, Row);
	}
	else
	{
		// Before him, on his side of every wall
		const FVector Ahead = P->GetActorForwardVector();
		FVector At = From + Ahead * 50.0;
		FHitResult Wall;
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(JunkOff), false, P);
		if (GetWorld()->LineTraceSingleByChannel(Wall, P->GetActorLocation(), At, ECC_WorldStatic, Params))
		{
			At = P->GetActorLocation() + FVector(0.0, 0.0, 10.0);
		}
		Thing = ACaveOddity::Pop(GetWorld(), Row, At, Ahead * 170.0 + FVector(0.0, 0.0, 130.0));
		if (Thing)
		{
			Thing->NewSafeSpot(P->GetActorLocation(), false);
		}
	}
	if (Thing && Kind == ECaveOddity::Dentures)
	{
		Thing->WindUp(TeethQuietAt, Now() + TeethStunned);
	}
}

void UCOMP_SeaJunk::NoteJump()
{
	if (Has(OnBitten) && GetOwner()->HasAuthority())
	{
		++Jumps;
		Multicast_Fx(ERYJunkFx::Shake);
		if (Jumps >= JunkLocal::JumpsForTeeth)
		{
			TakeOff(OnBitten, nullptr);
			OddLocal::Tell(Prisoner(), TEXT("Diş yere düştü! Sersemken uzaklaş."), ENotifySeverity::Success);
		}
	}
}

void UCOMP_SeaJunk::ShakeTeeth()
{
	using namespace JunkLocal;
	// His view as the server has it anyway; the client says nothing about it
	const ACH_Prisoner* P = Prisoner();
	const float Yaw = static_cast<float>((P->GetController() ? P->GetControlRotation() : P->GetActorRotation()).Yaw);
	const float Turned = FMath::FindDeltaAngleDegrees(LastYaw, Yaw);
	LastYaw = Yaw;
	if (FMath::Abs(Turned) < 0.5f)
	{
		return;
	}
	Swing = Turned * Swing < 0.f ? Turned : Swing + Turned;
	if (FMath::Abs(Swing) < SwingDegrees || Swing * LastSwing > 0.f)
	{
		return; // not far enough, or still the same way round
	}
	Swings = Now() - LastSwingAt < SwingWithin ? Swings + 1 : 1;
	LastSwing = Swing;
	LastSwingAt = Now();
	if (Swings > 1)
	{
		Multicast_Fx(ERYJunkFx::Shake);
	}
	if (Swings >= SwingsForTeeth)
	{
		TakeOff(OnBitten, nullptr);
		OddLocal::Tell(P, TEXT("Silkeledin! Sersemken uzaklaş."), ENotifySeverity::Success);
	}
}

UCOMP_SeaJunk* UCOMP_SeaJunk::InReach(const ACH_Prisoner* By, uint16& OutWhat)
{
	using namespace JunkLocal;
	OutWhat = 0;
	if (Wearers.Num() == 0 || !OddLocal::HandsFree(By) || ACaveOddity::HelpedBy(By))
	{
		return nullptr;
	}
	const FVector Eye = By->GetPawnViewLocation();
	const FVector Look = (By->GetController() ? By->GetControlRotation() : By->GetBaseAimRotation()).Vector();
	UCOMP_SeaJunk* Found = nullptr;
	double Best = PullLook;
	for (const TWeakObjectPtr<UCOMP_SeaJunk>& Weak : Wearers)
	{
		UCOMP_SeaJunk* J = Weak.Get();
		if (!J || J->GetOwner() == By || J->GetWorld() != By->GetWorld())
		{
			continue;
		}
		for (const uint16 What : { static_cast<uint16>(OnUndies), static_cast<uint16>(OnHelmet), static_cast<uint16>(OnRing), static_cast<uint16>(OnBitten) })
		{
			if (!J->Has(What))
			{
				continue;
			}
			const FVector To = J->PlaceOf(What) - Eye;
			const double Dot = FVector::DotProduct(To.GetSafeNormal(), Look);
			if (To.Size() > PullReach || Dot < Best)
			{
				continue;
			}
			FCollisionQueryParams Params(SCENE_QUERY_STAT(JunkPull), false, By);
			Params.AddIgnoredActor(J->GetOwner());
			if (!By->GetWorld()->LineTraceTestByChannel(Eye, Eye + To, ECC_Visibility, Params)) // not through a wall
			{
				Best = Dot;
				Found = J;
				OutWhat = What;
			}
		}
	}
	return Found;
}

bool UCOMP_SeaJunk::HandlePull(ACH_Prisoner* By)
{
	// Who: the caller is the prisoner's own interaction component; both his hands must be free. How far: InReach measures it here, with the server's
	// own bodies and view. How often: once in 0.4 s for whoever is pulled at.
	uint16 What = 0;
	UCOMP_SeaJunk* From = By && By->HasAuthority() ? InReach(By, What) : nullptr;
	if (!From)
	{
		return false;
	}
	if (From->Now() < From->NextPull)
	{
		return true;
	}
	From->NextPull = From->Now() + 0.4;
	From->TakeOff(What, By);
	OddLocal::Tell(From->Prisoner(), What == OnBitten ? TEXT("Arkadaşın dişi paçandan söktü!") : What == OnRing ? TEXT("Arkadaşın simidini aldı.") : TEXT("Oh be, dünya varmış! Arkadaşın çıkardı."), ENotifySeverity::Success);
	return true;
}

void UCOMP_SeaJunk::Server_TakeOff_Implementation()
{
	// Who: the owner of this component, on his feet (MayDrop) and with nothing in his hands. How far: only what is on his own body, and only once it
	// is loose (OwnTakeOff). How often: NextTakeOff. What comes off, the server finds out.
	const ACH_Prisoner* P = Prisoner();
	const uint16 What = OwnTakeOff();
	if (!P || What == 0 || Now() < NextTakeOff || !P->GetCarryComponent()->MayDrop() || P->GetCarryComponent()->WhatIsInHands() != ERYInHands::Nothing)
	{
		return;
	}
	NextTakeOff = Now() + 0.35;
	TakeOff(What, nullptr);
}

// =====================================================================================================================
// Ticking
// =====================================================================================================================

void UCOMP_SeaJunk::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (!Prisoner())
	{
		return;
	}
	if (GetOwner()->HasAuthority())
	{
		ServerTick();
	}
	if (Flags != 0 && URYTactileFX::ShowsCosmetics(this))
	{
		ShowTick();
	}
}

void UCOMP_SeaJunk::ServerTick()
{
	using namespace JunkLocal;
	const ACH_Prisoner* P = Prisoner();
	const double Time = Now();
	uint16 New = Flags;
	if (Has(OnHead) && !Has(OnHeadLoose) && Time - HeadSince > AloneAfter)
	{
		New |= OnHeadLoose;
		OddLocal::Tell(P, FString::Printf(TEXT("Gevşedi! %s ile kendin çıkarabilirsin."), *RYUseKeys::Tag(RYUseKeys::DropKey())), ENotifySeverity::Success);
	}
	if (Has(OnRing) && !Has(OnRingLoose) && Time - RingSince > AloneAfter)
	{
		New |= OnRingLoose;
		OddLocal::Tell(P, FString::Printf(TEXT("Simidin havası indi. %s ile çıkarabilirsin."), *RYUseKeys::Tag(RYUseKeys::DropKey())), ENotifySeverity::Success);
	}
	New &= Time > StinkUntil ? ~OnStink : ~0;
	New &= Time > SootUntil ? ~OnSoot : ~0;
	New &= Time > SootEyesUntil ? ~OnSootEyes : ~0;
	ChangeFlags(New);

	if (Has(OnBitten) && Time > TeethQuietAt)
	{
		TakeOff(OnBitten, nullptr);
		OddLocal::Tell(P, TEXT("Takma dişin yayı boşaldı."), ENotifySeverity::Success);
	}
	else if (Has(OnBitten))
	{
		ShakeTeeth();
	}
	if (Has(OnHelmet) && Time >= NextVoice)
	{
		// The gas of the cave takes the pitch away now and then; the helmet gives it back
		NextVoice = Time + 2.0;
		if (P->GetStashComponent()->VoicePitchSemitones == 0.f)
		{
			P->GetStashComponent()->ApplyVoicePitchEffect(DeepVoice, 600.f);
		}
	}
	if (Has(OnStink) && Time >= NextSmell)
	{
		NextSmell = Time + 1.0;
		for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
		{
			if (*It != P && FVector::Dist(It->GetActorLocation(), P->GetActorLocation()) < SmellReach && It->GetSeaJunk())
			{
				It->GetSeaJunk()->CoughNow();
			}
		}
	}
	if (Has(OnRing) && Time >= NextBump)
	{
		Bump();
	}
}

void UCOMP_SeaJunk::Bump()
{
	using namespace JunkLocal;
	ACH_Prisoner* P = Prisoner();
	if (P->IsSeated() || P->IsTased() || P->IsAdminFlying())
	{
		return;
	}
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		ACharacter* Other = *It;
		ACH_Prisoner* Mate = Cast<ACH_Prisoner>(Other);
		if (Other == P || (!Mate && !Other->IsA<AAI_GuardPatrol>()) || (Mate && (Mate->IsSeated() || Mate->IsTased() || Mate->IsAdminFlying())))
		{
			continue;
		}
		const FVector Off = Other->GetActorLocation() - P->GetActorLocation();
		if (FMath::Abs(Off.Z) > 130.0 || Off.Size2D() > BumpReach)
		{
			continue;
		}
		const FVector Way = Off.SizeSquared2D() > 1.0 ? Off.GetSafeNormal2D() : P->GetActorForwardVector();
		if (FVector::DotProduct(P->GetVelocity() - Other->GetVelocity(), Way) < BumpSpeed)
		{
			continue; // side by side is no bump
		}
		NextBump = Now() + 0.6;
		Other->LaunchCharacter(Way * 560.0 + FVector(0.0, 0.0, 280.0), true, true);
		P->LaunchCharacter(Way * -300.0 + FVector(0.0, 0.0, 180.0), true, true);
		ACaveOddity::KnockFrom(Mate);
		OddLocal::Tell(Mate, TEXT("BOİNG! Can simidine çarptın."), ENotifySeverity::Warning);
		Multicast_Fx(ERYJunkFx::Bounce);
		return;
	}
}

// =====================================================================================================================
// Every machine
// =====================================================================================================================

float UCOMP_SeaJunk::PaceOf(const ACH_Prisoner* Prisoner)
{
	const UCOMP_SeaJunk* J = Prisoner ? Prisoner->GetSeaJunk() : nullptr;
	if (!J || J->Flags == 0)
	{
		return 1.f;
	}
	const uint16 Boots = J->Flags & OnBoots;
	return (J->Has(OnBitten) ? JunkLocal::BittenPace : 1.f) * (Boots == OnBoots ? JunkLocal::TwoBootsPace : Boots != 0 ? JunkLocal::OneBootPace : 1.f);
}

bool UCOMP_SeaJunk::Stinks(const ACH_Prisoner* Who)
{
	const UCOMP_SeaJunk* J = Of(Who);
	return J && J->Has(OnStink);
}

bool UCOMP_SeaJunk::AnyWorn() { return JunkLocal::Wearers.Num() > 0; }

bool UCOMP_SeaJunk::CanPull(const ACH_Prisoner* By)
{
	uint16 What = 0;
	return InReach(By, What) != nullptr;
}

FText UCOMP_SeaJunk::PullPrompt(const ACH_Prisoner* By)
{
	uint16 What = 0;
	if (!InReach(By, What))
	{
		return FText::GetEmpty();
	}
	return RYUseKeys::Line(ERYUse::Take, What == OnUndies ? TEXT("DONU SURATINDAN ÇEK") : What == OnHelmet ? TEXT("BAŞLIĞI ÇEK ÇIKAR") : What == OnRing ? TEXT("SİMİDİ ÇIKAR") : TEXT("DİŞİ PAÇASINDAN SÖK"));
}

uint16 UCOMP_SeaJunk::OwnTakeOff() const
{
	if (Has(OnHead) && Has(OnHeadLoose))
	{
		return Has(OnHelmet) ? OnHelmet : OnUndies;
	}
	if (Has(OnRing) && Has(OnRingLoose))
	{
		return OnRing;
	}
	if (Has(OnBoots)) // G-166: with the rod or the pick in his hand too; what can be dropped goes first (WhatIsInHands)
	{
		return Has(OnBootRight) ? OnBootRight : OnBootLeft;
	}
	return 0;
}

FString UCOMP_SeaJunk::GetTakeOffHint() const
{
	const uint16 What = OwnTakeOff();
	if (What == 0)
	{
		return FString();
	}
	if ((What & OnBoots) != 0 && (Flags & OnBoots) == OnBoots && Now() - BootsSince > JunkLocal::BootsHintSeconds)
	{
		// A pair is worn for long, the line would never leave the screen: only when he looks down at them. G-166: a single one makes him limp, its line stays
		const ACH_Prisoner* P = Prisoner();
		if (!P || FRotator::NormalizeAxis(P->GetControlRotation().Pitch) > -40.0)
		{
			return FString();
		}
	}
	const TCHAR* Words = What == OnUndies ? TEXT(" Donu Çıkar") : What == OnHelmet ? TEXT(" Başlığı Çıkar") : What == OnRing ? TEXT(" Simidi Çıkar") : TEXT(" Çizmeyi Çıkar");
	return RYUseKeys::Tag(RYUseKeys::DropKey()) + Words;
}

bool UCOMP_SeaJunk::HandleTakeOffKey()
{
	if (OwnTakeOff() != 0)
	{
		Server_TakeOff();
		return true;
	}
	if (Has(OnHead | OnRing))
	{
		OddLocal::Tell(Prisoner(), TEXT("Sıkışmış! Bir arkadaşın çeksin ya da biraz bekle."), ENotifySeverity::Warning);
		return true;
	}
	return false;
}

FVector UCOMP_SeaJunk::PlaceOf(uint16 What) const
{
	const double Up = (What & OnHead) != 0 ? 62.0 : What == OnRing ? -5.0 : -60.0;
	return GetOwner()->GetActorLocation() + FVector(0.0, 0.0, Up);
}

void UCOMP_SeaJunk::Apply()
{
	using namespace JunkLocal;
	const uint16 Before = Shown;
	Shown = Flags;
	Wearers.RemoveAll([this](const TWeakObjectPtr<UCOMP_SeaJunk>& J) { return !J.IsValid() || J.Get() == this; });
	if (Has(OnPullable))
	{
		Wearers.Add(this);
	}
	if (((Flags ^ Before) & OnBoots) != 0)
	{
		BootsSince = Now();
	}
	const bool bShows = URYTactileFX::ShowsCosmetics(this);
	SetComponentTickEnabled(Flags != 0);
	// The flies want every frame; teeth and ring a few times in ten; everything else has time
	SetComponentTickInterval(Has(OnStink) && bShows ? 0.f : Has(OnRing | OnBitten) ? 0.03f : 0.2f);
	if (bShows)
	{
		ShowPieces();
		ShowFlies();
		ShowSoot(Has(OnSoot));
		ShowHair(!Has(OnHelmet));
		BindSteps();
		RefreshView();
	}
}

UStaticMeshComponent* UCOMP_SeaJunk::Draw(ACharacter* Who, const FPiece& Piece, float Scale)
{
	USkeletalMeshComponent* Body = Who ? Who->GetMesh() : nullptr;
	const USkeletalMesh* Asset = Body ? Body->GetSkeletalMeshAsset() : nullptr;
	UStaticMesh* Mesh = Asset ? JunkLocal::Model(Piece.Model) : nullptr;
	if (!Mesh)
	{
		return nullptr; // not imported yet
	}
	// Its place in the rest pose, turned into an offset from the bone, so that it goes along with every animation (as ACH_Prisoner::RefreshChestCard)
	const FReferenceSkeleton& Ref = Asset->GetRefSkeleton();
	FTransform BoneInMesh = FTransform::Identity;
	for (int32 Bone = Ref.FindBoneIndex(Piece.Bone); Bone != INDEX_NONE; Bone = Ref.GetParentIndex(Bone))
	{
		BoneInMesh = BoneInMesh * Ref.GetRefBonePose()[Bone];
	}
	const FTransform InMesh(FRotator(0.f, 90.f, 0.f), Piece.At); // a model looks along +X, the body along +Y
	const FTransform OnBone = InMesh.GetRelativeTransform(BoneInMesh);
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Who, NAME_None, RF_Transient);
	JunkLocal::SetUp(C, Mesh);
	C->SetupAttachment(Body, Piece.Bone);
	C->SetRelativeLocationAndRotation(OnBone.GetLocation(), OnBone.GetRotation());
	C->SetRelativeScale3D(FVector(1.0, Piece.Mirror, 1.0) * Scale * Body->GetComponentScale().GetAbsMax()); // absolute: the bones carry a scale of 100; a tall one is a larger body
	C->RegisterComponent();
	return C;
}

UStaticMeshComponent* UCOMP_SeaJunk::DrawUndiesOn(ACharacter* Who)
{
	return URYTactileFX::ShowsCosmetics(Who) ? Draw(Who, Pieces[0], 1.f) : nullptr;
}

void UCOMP_SeaJunk::ShowPieces()
{
	ACH_Prisoner* P = Prisoner();
	const USkeletalMesh* Asset = P && P->GetMesh() ? P->GetMesh()->GetSkeletalMeshAsset() : nullptr;
	if (!Asset)
	{
		return; // ShowTick comes back
	}
	const bool bNewBody = WornOn.Get() != Asset;
	WornOn = Asset;
	Worn.SetNum(NumPieces);
	for (int32 i = 0; i < NumPieces; ++i)
	{
		const FPiece& Piece = Pieces[i];
		const bool bOn = Has(Piece.On);
		if (Worn[i] && (!bOn || bNewBody))
		{
			Worn[i]->DestroyComponent();
			Worn[i] = nullptr;
		}
		if (bOn && !Worn[i])
		{
			float Scale = 1.f;
			FVector Unused = FVector::ZeroVector;
			if ((Piece.On & OnHead) != 0 && P->GetAvatarComponent())
			{
				P->GetAvatarComponent()->GetHeadlamp(Unused, Scale); // a bigger head has a bigger lamp
			}
			Worn[i] = Draw(P, Piece, Scale > 0.f ? Scale : 1.f);
		}
	}
}

void UCOMP_SeaJunk::ShowFlies()
{
	using namespace JunkLocal;
	if (Has(OnStink) == (Flies.Num() > 0))
	{
		return;
	}
	for (UStaticMeshComponent* Fly : Flies)
	{
		if (Fly)
		{
			Fly->DestroyComponent();
		}
	}
	Flies.Reset();
	UStaticMesh* Mesh = Has(OnStink) ? Model(TEXT("SM_Junk_StinkFly")) : nullptr;
	for (int32 i = 0; Mesh && i < NumFlies; ++i)
	{
		UStaticMeshComponent* Fly = NewObject<UStaticMeshComponent>(GetOwner(), NAME_None, RF_Transient);
		SetUp(Fly, Mesh);
		Fly->SetCullDistance(2500.f);
		Fly->SetupAttachment(GetOwner()->GetRootComponent());
		Fly->RegisterComponent();
		Flies.Add(Fly);
	}
}

void UCOMP_SeaJunk::ShowHair(bool bShow)
{
	const ACH_Prisoner* P = Prisoner();
	if (bShow && !bHairHidden)
	{
		return;
	}
	bHairHidden = !bShow;
	for (const ERYAvatarSlot Slot : { ERYAvatarSlot::Hair, ERYAvatarSlot::Hat })
	{
		// Not its visibility: that follows the body's (UCOMP_Avatar::SyncWithLeader)
		if (USkeletalMeshComponent* Part = P && P->GetAvatarComponent() ? P->GetAvatarComponent()->GetPart(Slot) : nullptr; Part && Part->bRenderInMainPass != bShow)
		{
			Part->SetRenderInMainPass(bShow);
			Part->SetRenderInDepthPass(bShow);
		}
	}
}

void UCOMP_SeaJunk::ShowSoot(bool bBlack)
{
	const FName Skin(TEXT("SkinTone"));
	const ACH_Prisoner* P = Prisoner();
	const USkeletalMeshComponent* Body = P ? P->GetMesh() : nullptr;
	if (!bBlack)
	{
		for (const FBlackened& One : Blackened)
		{
			UMaterialInstanceDynamic* Look = One.Look.Get();
			if (Look && Look->K2_GetVectorParameterValue(Skin).Equals(JunkLocal::Black(One.Was), 0.002f)) // else he has been dressed anew meanwhile
			{
				Look->SetVectorParameterValue(Skin, One.Was);
			}
		}
		Blackened.Reset();
		return;
	}
	for (int32 i = 0; Body && i < Body->GetNumMaterials(); ++i)
	{
		UMaterialInstanceDynamic* Look = Cast<UMaterialInstanceDynamic>(Body->GetMaterial(i));
		if (!Look)
		{
			continue;
		}
		const FLinearColor Tone = Look->K2_GetVectorParameterValue(Skin);
		FBlackened* Known = Blackened.FindByPredicate([Look](const FBlackened& One) { return One.Look.Get() == Look; });
		if (Known && Tone.Equals(JunkLocal::Black(Known->Was), 0.002f))
		{
			continue;
		}
		if (!Known)
		{
			Known = &Blackened.AddDefaulted_GetRef();
			Known->Look = Look;
		}
		Known->Was = Tone;
		Look->SetVectorParameterValue(Skin, JunkLocal::Black(Tone));
	}
}

void UCOMP_SeaJunk::RefreshView()
{
	const ACH_Prisoner* P = Prisoner();
	const bool bOutside = !P || P->IsThirdPerson();
	for (int32 i = 0; i < Worn.Num() && i < NumPieces; ++i)
	{
		if (Worn[i] && Worn[i]->bOwnerNoSee != (Pieces[i].bHidden && !bOutside))
		{
			Worn[i]->SetOwnerNoSee(Pieces[i].bHidden && !bOutside);
		}
	}
	const bool bOwnView = P && P->IsLocallyControlled() && !bOutside;
	APlayerController* PC = bOwnView ? Cast<APlayerController>(P->GetController()) : nullptr;
	if (!View && PC && PC->IsLocalController() && Has(OnHead | OnSootEyes))
	{
		View = CreateWidget<UWBP_JunkView>(PC, UWBP_JunkView::StaticClass());
		if (View)
		{
			View->AddToViewport(-5); // below the HUD (0) and the one of the stations (-1)
		}
	}
	if (View)
	{
		View->Show(bOwnView && Has(OnUndies), bOwnView && Has(OnHelmet), bOwnView && Has(OnSootEyes));
	}
}

void UCOMP_SeaJunk::ShowTick()
{
	using namespace JunkLocal;
	const ACH_Prisoner* P = Prisoner();
	const double Time = Now();
	const bool bOwnView = P->IsLocallyControlled() && !P->IsThirdPerson();
	if (Time >= NextLook)
	{
		// He may have been dressed, possessed or given another body meanwhile
		NextLook = Time + 0.25;
		if (P->GetMesh() && WornOn.Get() != P->GetMesh()->GetSkeletalMeshAsset())
		{
			ShowPieces();
		}
		if (Has(OnHelmet))
		{
			ShowHair(false);
		}
		if (Has(OnSoot))
		{
			ShowSoot(true);
		}
		BindSteps();
		RefreshView();
	}
	if (Time >= NextPuff && Has(OnStink | OnSootEyes))
	{
		NextPuff = Time + (Has(OnSootEyes) ? 0.35 : 1.0);
		if (Has(OnSootEyes) && !bOwnView)
		{
			URYTactileFX::Burst(this, PlaceOf(OnHelmet) + FVector(0.0, 0.0, 14.0), FVector::UpVector, FRYBurstParams::Smoke(FLinearColor(0.05f, 0.05f, 0.05f), 2));
		}
		if (Has(OnStink))
		{
			URYTactileFX::Burst(this, PlaceOf(OnRing) - FVector(0.0, 0.0, bOwnView ? 25.0 : 0.0), FVector::UpVector, FRYBurstParams::Smoke(FLinearColor(0.32f, 0.45f, 0.08f), 2));
		}
	}
	for (int32 i = 0; i < Flies.Num(); ++i)
	{
		if (UStaticMeshComponent* Fly = Flies[i])
		{
			// Each its own way round his head
			const double Turn = Time * (2.6 + 0.7 * i) * (i % 2 ? -1.0 : 1.0) + i * 1.9;
			const double Far = 44.0 + 9.0 * FMath::Sin(Time * 3.1 + i * 2.3);
			const FVector At(FMath::Cos(Turn) * Far, FMath::Sin(Turn) * Far, 58.0 + 13.0 * FMath::Sin(Time * (2.2 + 0.4 * i) + i));
			Fly->SetRelativeLocationAndRotation(At, FRotator(0.f, static_cast<float>(FMath::RadiansToDegrees(Turn)) + (i % 2 ? -90.f : 90.f), 0.f));
		}
	}
	if (Has(OnBitten))
	{
		// It chews: the lower jaw goes up and down round the hinge
		const UStaticMeshComponent* Upper = Worn.IsValidIndex(NumPieces - 1) ? Worn[NumPieces - 2].Get() : nullptr;
		if (UStaticMeshComponent* Lower = Upper ? Worn[NumPieces - 1].Get() : nullptr)
		{
			Lower->SetRelativeRotation(Upper->GetRelativeRotation().Quaternion() * FRotator(-7.0 - 7.0 * FMath::Sin(Time * 19.0), 0.0, 0.0).Quaternion());
		}
		if (Time >= NextChatter)
		{
			NextChatter = Time + FMath::FRandRange(0.3, 0.45);
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, PlaceOf(OnBitten), 0.3f, FMath::FRandRange(1.5f, 1.9f));
		}
	}
}

void UCOMP_SeaJunk::BindSteps()
{
	const ACH_Prisoner* P = Prisoner();
	URYCharacterAnimInstance* Anim = Has(OnBoots) && P && P->GetMesh() ? Cast<URYCharacterAnimInstance>(P->GetMesh()->GetAnimInstance()) : nullptr;
	if (Anim == StepAnim.Get())
	{
		return;
	}
	if (URYCharacterAnimInstance* Old = StepAnim.Get())
	{
		Old->OnFootPlant.Remove(StepHandle);
	}
	StepAnim = Anim;
	StepHandle = Anim ? Anim->OnFootPlant.AddUObject(this, &UCOMP_SeaJunk::OnStep) : FDelegateHandle();
}

void UCOMP_SeaJunk::OnStep(bool bLeft)
{
	ACH_Prisoner* P = Prisoner();
	if (!P || !Has(bLeft ? OnBootLeft : OnBootRight) || P->GetVelocity().Size2D() < 30.0 || !P->GetCharacterMovement() || !P->GetCharacterMovement()->IsMovingOnGround())
	{
		return;
	}
	// The water in it: a squelch each step
	const FVector At = P->GetActorLocation() - FVector(0.0, 0.0, 80.0);
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Splash, At, 0.22f, FMath::FRandRange(0.6f, 0.75f));
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, At, 0.12f, FMath::FRandRange(0.65f, 0.8f));
	if ((Flags & OnBoots) != OnBoots)
	{
		URYTactileFX::CameraKick(P, FVector(0.0, 0.0, -1.8), FRotator(-0.4f, 0.f, -0.9f)); // limps; small enough that nobody gets sick
	}
}

void UCOMP_SeaJunk::Multicast_Fx_Implementation(ERYJunkFx Fx)
{
	ACH_Prisoner* P = Prisoner();
	if (!P || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const FVector Head = PlaceOf(OnHelmet), Waist = PlaceOf(OnRing), Leg = PlaceOf(OnBitten);
	switch (Fx)
	{
	case ERYJunkFx::StickOn: // wet cloth or rubber on skin
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Splash, Head, 0.7f, 0.8f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, Head, 0.8f, 0.8f);
		URYTactileFX::Burst(this, Head, FVector::UpVector, FRYBurstParams::Splash(6));
		URYTactileFX::CameraKick(P, FVector(-4.0, 0.0, 0.0), FRotator(3.f, 0.f, 0.f));
		break;
	case ERYJunkFx::Clonk:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Head, 1.f, 1.7f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Ratchet, Head, 0.4f, 0.7f);
		URYTactileFX::CameraKick(P, FVector(0.0, 0.0, -4.0), FRotator(-3.f, 0.f, 0.f));
		break;
	case ERYJunkFx::RipOff:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, Waist, 1.f, 1.3f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, Waist, 0.4f, 0.8f);
		break;
	case ERYJunkFx::PopOff: // like a cork
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Pump, Head, 1.f, 1.9f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Head, 1.f, 0.6f);
		URYTactileFX::Burst(this, Head, FVector::UpVector, FRYBurstParams::Steam(6));
		URYTactileFX::FovPunch(P, 4.f);
		break;
	case ERYJunkFx::Bounce:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, Waist, 1.f, 0.6f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Pump, Waist, 0.8f, 1.2f);
		URYTactileFX::ShakeNearby(this, Waist, 250.f, 0.5f);
		break;
	case ERYJunkFx::Bite:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Leg, 0.8f, 1.7f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Leg, 1.f, 1.f);
		URYTactileFX::CameraKick(P, FVector(0.0, 0.0, 2.5), FRotator(-2.f, 0.f, 0.f));
		break;
	case ERYJunkFx::Shake:
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Leg, 0.7f, FMath::FRandRange(1.f, 1.3f));
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, Leg, 0.5f, 1.2f);
		break;
	}
}
