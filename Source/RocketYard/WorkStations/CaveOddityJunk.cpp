// Rocket Yard - G-165: the junk from the fishing hook while it lies about, is carried or thrown. What somebody wears of it is in UCOMP_SeaJunk.
#include "WorkStations/CaveOddity.h"

#include "AI_And_Events/AI_GuardPatrol.h"
#include "Components/CapsuleComponent.h"
#include "Components/ShapeComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/HitResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_SeaJunk.h"
#include "WorkStations/OddityLocal.h"

namespace OddJunk
{
	constexpr float StinkSeconds = 30.f;    // the sock rubs off for so long
	constexpr double GraceInWater = 0.8;    // the mine comes out of the sea: it does not go off in there at once
	constexpr double FlyMost = 0.9;         // s, FlyOnto
	constexpr double HitEdge = 16.0;        // cm round a body a thrown thing still hits
	constexpr double AimReach = 260.0, AimLook = 0.8;
	constexpr float NoiseRange = 3500.f;    // so far guards hear the mine
	constexpr double BiteReach = 50.0;

	FVector LookOf(const ACH_Prisoner* Who) { return (Who->GetController() ? Who->GetControlRotation() : Who->GetBaseAimRotation()).Vector(); }
}

FName ACaveOddity::JunkRow(ECaveOddity What)
{
	switch (What)
	{
	case ECaveOddity::Soap:        return TEXT("Junk_Soap");
	case ECaveOddity::SeaMine:     return TEXT("Junk_SeaMine");
	case ECaveOddity::Undies:      return TEXT("Junk_Undies");
	case ECaveOddity::Sock:        return TEXT("Junk_Sock");
	case ECaveOddity::Dentures:    return TEXT("Junk_Dentures");
	case ECaveOddity::DiverHelmet: return TEXT("Junk_DiverHelmet");
	case ECaveOddity::SwimRing:    return TEXT("Junk_SwimRing");
	case ECaveOddity::YellowBoot:  return TEXT("Junk_YellowBoot");
	default:                       return NAME_None;
	}
}

ACaveOddity* ACaveOddity::PopInHands(ACH_Prisoner* Who, FName Row)
{
	if (!IsValid(Who))
	{
		return nullptr;
	}
	ACaveOddity* O = Pop(Who->GetWorld(), Row, Who->GetActorLocation() + FVector(0.0, 0.0, 30.0), FVector(0.0, 0.0, 60.0));
	if (O)
	{
		O->SafeSpot = Who->GetActorLocation();
		if (OddLocal::HandsFree(Who))
		{
			O->PickUp(Who);
		}
	}
	return O;
}

void ACaveOddity::FlyOnto(ACH_Prisoner* Who)
{
	FlyTarget = Who;
	bThrown = true;
	FlewFrom = GetActorLocation();
}

void ACaveOddity::WindUp(double InQuietAt, double InStunUntil)
{
	QuietAt = InQuietAt;
	StunUntil = InStunUntil;
}

void ACaveOddity::TidyJunk(const UWorld* World, int32 Most)
{
	TArray<ACaveOddity*> Lying; // the oldest first, as in the list of all
	for (const TWeakObjectPtr<ACaveOddity>& Weak : OddLocal::All)
	{
		if (ACaveOddity* O = Weak.Get(); O && O->IsJunk() && O->GetWorld() == World && O->Place == EPlace::Resting && !O->GetAttachParentActor())
		{
			Lying.Add(O);
		}
	}
	for (int32 i = 0; i < Lying.Num() - Most; ++i)
	{
		Lying[i]->Destroy();
	}
}

double ACaveOddity::ServerNow() const
{
	const AGameStateBase* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	return GS ? GS->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
}

// =====================================================================================================================
// Server
// =====================================================================================================================

bool ACaveOddity::TickJunk(ACH_Prisoner* Holder)
{
	if (IsHidden())
	{
		return true; // gone off or gone back into the sea; the last effect is still on its way to the clients
	}
	const double Now = GetWorld()->GetTimeSeconds();
	switch (Info.Kind)
	{
	case ECaveOddity::SeaMine:
		if (!Holder && Place == EPlace::Loose && (bHandled || Now - PoppedAt > OddJunk::GraceInWater) && USeaWaterLibrary::IsPointInWater(this, GetActorLocation()))
		{
			Explode(true);
			return true;
		}
		if (ServerNow() >= BangAt)
		{
			Explode(false);
			return true;
		}
		break;
	case ECaveOddity::Sock:
		if (Now >= NextStink)
		{
			NextStink = Now + 1.0;
			const FVector At = Centre();
			for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
			{
				if (UCOMP_SeaJunk* J = It->GetSeaJunk())
				{
					if (*It == Holder)
					{
						J->StinkUp(OddJunk::StinkSeconds);
					}
					else if (FVector::Dist(It->GetActorLocation(), At) < Info.Range)
					{
						J->CoughNow();
					}
				}
			}
		}
		break;
	case ECaveOddity::Dentures:
		if (const bool bLively = Now < QuietAt && Now >= StunUntil; bLively != bLit)
		{
			bLit = bLively;
			if (Place == EPlace::Resting)
			{
				SetNetUpdateFrequency(bLively ? 20.f : 2.f);
			}
			Wake();
			ForceNetUpdate();
		}
		break;
	default:
		break;
	}
	return false;
}

void ACaveOddity::Explode(bool bInSea)
{
	const FVector At = Centre();
	ACH_Prisoner* Holder = GetHolder();
	Release();
	Place = EPlace::Resting;
	Body->SetSimulatePhysics(false);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetActorHiddenInGame(true); // this is what "gone off" means (TickJunk); the actor itself stays for the noise
	bLit = false;
	SetLifeSpan(1.5f);

	if (bInSea)
	{
		float SeaZ = static_cast<float>(At.Z);
		USeaWaterLibrary::GetWaterSurfaceAt(this, At, SeaZ);
		Multicast_Fx(ECaveOddityFx::Geyser, FVector(At.X, At.Y, SeaZ), 1.f);
		OddLocal::Tell(LastHands.Get(), TEXT("FOŞŞŞ! Mayını deniz yuttu."), ENotifySeverity::Success);
		ForceNetUpdate();
		return;
	}
	Multicast_Fx(ECaveOddityFx::Boom, At, 1.f);
	ForceNetUpdate();
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		ACharacter* Person = *It;
		ACH_Prisoner* Mate = Cast<ACH_Prisoner>(Person);
		AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(Person);
		const FVector Off = Person->GetActorLocation() - At;
		const double Far = Off.Size();
		if ((!Mate && !Guard) || (Mate && Mate->IsAdminFlying()) || Far > Info.Range)
		{
			continue;
		}
		FCollisionQueryParams Params(SCENE_QUERY_STAT(JunkBang), false, this);
		Params.AddIgnoredActor(Holder);
		Params.AddIgnoredActor(Person);
		if (Person != Holder && GetWorld()->LineTraceTestByChannel(At + FVector(0.0, 0.0, 20.0), Person->GetActorLocation() + FVector(0.0, 0.0, 30.0), ECC_Visibility, Params))
		{
			continue; // behind a wall
		}
		const double Part = 1.0 - 0.5 * Far / FMath::Max(1.f, Info.Range);
		const FVector Way = Person == Holder || Off.SizeSquared2D() < 400.0 ? -Person->GetActorForwardVector() : Off.GetSafeNormal2D();
		const FVector Push = Way * (Info.Force * Part) + FVector(0.0, 0.0, Info.Lift * Part);
		if (Guard)
		{
			Guard->Fling(Push);
		}
		else if (UCOMP_SeaJunk* J = Mate->GetSeaJunk())
		{
			J->Blacken();
			J->Fling(Push, 3.f, TEXT("BUUUM! Suratın kapkara oldu."));
		}
	}
	AAI_GuardPatrol::CallToNoise(GetWorld(), At, OddJunk::NoiseRange, Info.GuardsCalled);
}

void ACaveOddity::TickSoap()
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < NextSlip)
	{
		return;
	}
	const FVector At = GetActorLocation();
	const double Top = At.Z + HalfSize().Z;
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		ACharacter* Person = *It;
		ACH_Prisoner* Mate = Cast<ACH_Prisoner>(Person);
		AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(Person);
		const FVector Run = Person->GetVelocity() * FVector(1.0, 1.0, 0.0);
		if ((!Mate && !Guard) || Run.Size() < 100.0 || FVector::Dist2D(Person->GetActorLocation(), At) > HalfSize().X + 28.0)
		{
			continue;
		}
		const double Feet = Person->GetActorLocation().Z - Person->GetSimpleCollisionHalfHeight();
		if (Feet > Top + 20.0 || Feet < Top - 50.0 || (Guard && Guard->GetDownPhase() != 0))
		{
			continue;
		}
		const FVector Way = Run.GetSafeNormal();
		const FVector Push = Way * FMath::Max(380.0, Run.Size() * 0.9) + FVector(0.0, 0.0, 240.0);
		if (Guard)
		{
			Guard->Fling(Push);
			OddLocal::Tell(LastHands.Get(), TEXT("Gardiyan sabuna bastı!"), ENotifySeverity::Success);
		}
		else if (!Mate->GetSeaJunk() || !Mate->GetSeaJunk()->Fling(Push, 2.5f, TEXT("Sabuna bastın!")))
		{
			continue;
		}
		Multicast_Fx(ECaveOddityFx::Slip, At, 1.f);
		Loosen(Way * -260.0 + FVector::CrossProduct(FVector::UpVector, Way) * FMath::FRandRange(-160.0, 160.0) + FVector(0.0, 0.0, 160.0)); // it shoots out backwards
		NextSlip = Now + 1.5;
		return;
	}
}

void ACaveOddity::TickDentures(float DeltaSeconds)
{
	if (!bLit)
	{
		return; // dizzy, or run down for good
	}
	const double Now = GetWorld()->GetTimeSeconds();
	const FVector At = GetActorLocation();
	ACH_Prisoner* Prey = nullptr;
	double Best = Info.Range;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const UCOMP_SeaJunk* J = It->GetSeaJunk();
		const double Far = FVector::Dist2D(It->GetActorLocation(), At);
		if (J && Far < Best && FMath::Abs(It->GetActorLocation().Z - At.Z) < 180.0 && !It->IsTased() && J->CanTake(ECaveOddity::Dentures))
		{
			Best = Far;
			Prey = *It;
		}
	}
	if (Prey && Best < OddJunk::BiteReach && FMath::Abs(Prey->GetActorLocation().Z - At.Z) < 130.0 && Prey->GetSeaJunk()->Bite(QuietAt))
	{
		Destroy();
		return;
	}
	if (Now >= NextTurn)
	{
		NextTurn = Now + FMath::FRandRange(0.8, 2.2);
		RunYaw = FMath::FRandRange(-180.f, 180.f);
	}
	const bool bHunts = Prey && Now >= DodgeUntil;
	const float Wanted = bHunts ? static_cast<float>((Prey->GetActorLocation() - At).Rotation().Yaw) : RunYaw;
	const float Yaw = FMath::FixedTurn(static_cast<float>(GetActorRotation().Yaw), Wanted, 420.f * DeltaSeconds);
	const FVector Way = FRotator(0.f, Yaw, 0.f).Vector();
	const FVector Next = At + Way * (Info.Force * (Prey ? 1.f : 0.4f) * FMath::Min(DeltaSeconds, 0.1f));

	const FCollisionQueryParams Params(SCENE_QUERY_STAT(JunkTeeth), false, this);
	FHitResult Wall, Floor;
	const bool bWall = GetWorld()->LineTraceSingleByChannel(Wall, At + FVector(0.0, 0.0, 12.0), Next + Way * (HalfSize().X + 8.0) + FVector(0.0, 0.0, 12.0), ECC_WorldStatic, Params) && !Cast<APawn>(Wall.GetActor());
	const bool bFloor = !bWall && GetWorld()->LineTraceSingleByChannel(Floor, Next + FVector(0.0, 0.0, 25.0), Next - FVector(0.0, 0.0, HalfSize().Z + 40.0), ECC_WorldStatic, Params)
		&& Floor.ImpactNormal.Z > 0.6 && !Cast<APawn>(Floor.GetActor()) && !USeaWaterLibrary::IsPointInWater(this, Floor.ImpactPoint + FVector(0.0, 0.0, 5.0));
	if (!bFloor)
	{
		// Something stands there, or it goes down or into the water: round it
		if (Now >= DodgeUntil)
		{
			RunYaw = Yaw + (FMath::RandBool() ? 1.f : -1.f) * FMath::FRandRange(80.f, 170.f);
			DodgeUntil = Now + 0.7;
			NextTurn = Now + 1.2;
		}
		SetActorRotation(FRotator(0.f, Yaw, 0.f), ETeleportType::TeleportPhysics);
		return;
	}
	SetActorLocationAndRotation(FVector(Next.X, Next.Y, Floor.ImpactPoint.Z + HalfSize().Z), FRotator(0.f, Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
	SafeSpot = GetActorLocation();
}

bool ACaveOddity::ReachTarget(const FVector& At)
{
	ACH_Prisoner* To = FlyTarget.Get();
	if (!To)
	{
		return false;
	}
	const double Far = FVector::Dist(At, To->GetActorLocation() + FVector(0.0, 0.0, 40.0));
	const bool bLate = GetWorld()->GetTimeSeconds() - PoppedAt > OddJunk::FlyMost;
	if (Far > 110.0 && !bLate)
	{
		return false;
	}
	FlyTarget.Reset();
	if (Far < 400.0 && To->GetSeaJunk() && To->GetSeaJunk()->PutOn(Info.Kind)) // he may have taken a step meanwhile
	{
		Destroy();
		return true;
	}
	return false;
}

bool ACaveOddity::HitSomebody(const FVector& From, const FVector& To)
{
	if (Info.Kind != ECaveOddity::Undies && Info.Kind != ECaveOddity::DiverHelmet && Info.Kind != ECaveOddity::SwimRing && Info.Kind != ECaveOddity::Dentures)
	{
		return false;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner* Mate = Cast<ACH_Prisoner>(*It);
		AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(*It);
		const UCapsuleComponent* Capsule = It->GetCapsuleComponent();
		if ((!Mate && !Guard) || !Capsule || (Mate && (Mate->IsAdminFlying() || (Mate == Thrower.Get() && Now - ThrownAt < 0.7))))
		{
			continue;
		}
		const FVector Mid = It->GetActorLocation();
		const FVector Up(0.0, 0.0, Capsule->GetScaledCapsuleHalfHeight_WithoutHemisphere());
		FVector Here, There;
		FMath::SegmentDistToSegmentSafe(From, To, Mid - Up, Mid + Up, Here, There);
		if (FVector::Dist(Here, There) > Capsule->GetScaledCapsuleRadius() + OddJunk::HitEdge)
		{
			continue;
		}
		UCOMP_SeaJunk* J = Mate ? Mate->GetSeaJunk() : nullptr;
		const bool bOn = Guard ? Info.Kind == ECaveOddity::Undies && Guard->BlindWithUndies()
			: J && (Info.Kind == ECaveOddity::Dentures ? Now < QuietAt && J->Bite(QuietAt) : J->PutOn(Info.Kind, Thrower.Get()));
		if (bOn)
		{
			if (Guard)
			{
				OddLocal::Tell(Thrower.Get(), TEXT("Gardiyan donu suratına yedi! Kaç!"), ENotifySeverity::Success);
			}
			Destroy();
			return true;
		}
		// There is no place for it on him: off him it bounces
		bThrown = false;
		Body->SetPhysicsLinearVelocity(Body->GetPhysicsLinearVelocity() * -0.25 + FVector(0.0, 0.0, 90.0));
		Multicast_Fx(ECaveOddityFx::Thud, Here, 0.8f);
		return false;
	}
	return false;
}

void ACaveOddity::PutOnAimed(ACH_Prisoner* Prisoner)
{
	const FVector Eye = Prisoner->GetPawnViewLocation();
	const FVector Look = OddJunk::LookOf(Prisoner);
	ACH_Prisoner* Found = nullptr;
	double Best = OddJunk::AimLook;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		// The nearest point of his body to the look: from head to belly
		FVector Here, There;
		FMath::SegmentDistToSegmentSafe(Eye, Eye + Look * OddJunk::AimReach, It->GetActorLocation(), It->GetActorLocation() + FVector(0.0, 0.0, 65.0), Here, There);
		const FVector To = There - Eye;
		const double Dot = FVector::DotProduct(To.GetSafeNormal(), Look);
		if (*It == Prisoner || !It->GetSeaJunk() || To.Size() > OddJunk::AimReach || Dot < Best)
		{
			continue;
		}
		FCollisionQueryParams Params(SCENE_QUERY_STAT(JunkOnto), false, this);
		Params.AddIgnoredActor(Prisoner);
		Params.AddIgnoredActor(*It);
		if (!GetWorld()->LineTraceTestByChannel(Eye, There, ECC_Visibility, Params))
		{
			Best = Dot;
			Found = *It;
		}
	}
	if (!Found)
	{
		OddLocal::Tell(Prisoner, TEXT("Birine yaklaş ve ona bak."));
	}
	else if (Found->GetSeaJunk()->PutOn(Info.Kind, Prisoner))
	{
		Destroy(); // EndPlay frees the hands
	}
	else
	{
		OddLocal::Tell(Prisoner, TEXT("Onda buna yer yok!"));
	}
}

// =====================================================================================================================
// Pictures and sounds (every machine)
// =====================================================================================================================

void ACaveOddity::UpdateJunk()
{
	if (IsHidden())
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	const FVector At = Visual->GetComponentLocation();
	if (Info.Kind == ECaveOddity::SeaMine && bLit && BangAt > 0.f)
	{
		// Faster and faster, higher and higher
		const float Left = FMath::Clamp(static_cast<float>(BangAt - ServerNow()) / 6.f, 0.f, 1.f);
		if (Now >= NextBeep)
		{
			NextBeep = Now + FMath::Lerp(0.09f, 0.75f, Left);
			BeepAt = Now;
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, At, 1.f, FMath::Lerp(1.95f, 1.25f, Left));
			URYTactileFX::Flash(this, At + FVector(0.0, 0.0, HalfSize().Z + 6.0), FLinearColor(1.f, 0.05f, 0.02f), 900.f, 260.f, 0.1f);
		}
		if (!LampLook && Visual->GetNumMaterials() > 1 && Visual->GetMaterial(1))
		{
			LampLook = Visual->CreateDynamicMaterialInstance(1);
		}
		if (LampLook)
		{
			LampLook->SetScalarParameterValue(TEXT("Glow"), 12.f * FMath::Clamp(1.f - static_cast<float>(Now - BeepAt) / 0.14f, 0.f, 1.f));
		}
	}
	else if (Info.Kind == ECaveOddity::Sock && Now >= NextBeep)
	{
		NextBeep = Now + 1.2;
		URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Smoke(FLinearColor(0.32f, 0.45f, 0.08f), 3));
	}
	else if (Info.Kind == ECaveOddity::Dentures)
	{
		if (SecondVisual)
		{
			// The lower jaw goes round the hinge, which is the common origin of both
			const double Open = bLit ? 13.0 + 13.0 * FMath::Sin(Now * 26.0) : 0.0;
			if (bLit || !SecondVisual->GetRelativeRotation().IsNearlyZero())
			{
				SecondVisual->SetRelativeRotation(FRotator(-Open, 0.0, 0.0));
			}
		}
		if (bLit && Now >= NextBeep)
		{
			NextBeep = Now + 0.24;
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, At, 0.4f, FMath::FRandRange(1.5f, 1.8f));
		}
	}
}
