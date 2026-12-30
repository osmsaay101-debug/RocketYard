// Rocket Yard - G-240: what the smuggler sells for the hands. The smoke bomb bursts where it comes down after a throw, the alarm clock
// rings a while after it was wound up and draws guards to itself. They lie about, go into the bag and are carried like the finds.
#include "WorkStations/CaveOddity.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/SmokeCloud.h"
#include "AI_And_Events/WatchRules.h"
#include "Components/StaticMeshComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Player/CH_Prisoner.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "WorkStations/BeeSwarm.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/OddityLocal.h"
#include "WorkStations/Tuktuk.h"

FName ACaveOddity::ShopRow(FName ItemId)
{
	return ItemId == ABlackMarketShipBase::SmokeBombId || ItemId == ABlackMarketShipBase::AlarmClockId ? FName(*(TEXT("Shop_") + ItemId.ToString())) : NAME_None;
}

ABrakeCart* ACaveOddity::CartForToilet(const ACH_Prisoner* Prisoner)
{
	const ACaveOddity* O = CarriedBy(Prisoner);
	const ACaveHopper* Hopper = O && O->Info.Kind == ECaveOddity::GoldToilet ? HopperInReach(Prisoner) : nullptr;
	const ADailyCave* Cave = Hopper ? ADailyCave::Get(Prisoner->GetWorld()) : nullptr;
	ABrakeCart* Cart = Cave ? Cave->GetCart() : nullptr;
	return Cart && Cart->HasRoomForToilet() ? Cart : nullptr;
}

ATuktuk* ACaveOddity::TuktukForFind(const ACH_Prisoner* Prisoner, FVector& OutAt)
{
	const ACaveOddity* O = CarriedBy(Prisoner);
	if (!O || O->IsLoot() || O->IsShop() || O->IsGoodsPiece())
	{
		return nullptr;
	}
	FVector Start, End;
	Prisoner->GetInteractionTrace(Start, End);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FindOnTuktuk), false, Prisoner);
	Params.AddIgnoredActor(O);
	FHitResult Hit;
	ATuktuk* Tuktuk = Prisoner->GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) ? Cast<ATuktuk>(Hit.GetActor()) : nullptr;
	OutAt = Hit.ImpactPoint;
	return Tuktuk && Tuktuk->IsBedAt(Hit.ImpactPoint) && FMath::Abs(Tuktuk->GetSpeed()) < 60.f ? Tuktuk : nullptr;
}

bool ACaveOddity::TickShop()
{
	if (Info.Kind == ECaveOddity::SmokeBomb)
	{
		if (!bBurst)
		{
			return false;
		}
		ASmokeCloud::Open(GetWorld(), GetActorLocation());
		Destroy();
		return true;
	}
	if (Info.Kind == ECaveOddity::Beehive) // G-342
	{
		if (!bBurst)
		{
			return false;
		}
		ABeeSwarm::Burst(GetWorld(), GetActorLocation(), Thrower.Get());
		Destroy();
		return true;
	}
	if (Info.Kind != ECaveOddity::AlarmClock || !bLit)
	{
		return false;
	}
	const FWatchRulesRow& Rules = FWatchRulesRow::Get();
	const double Rung = ServerNow() - BangAt;
	if (Rung >= 0.5 * Rules.ClockRings * Called && Called < 2) // when it begins, and once more for whoever was busy then
	{
		++Called;
		if (AAI_GuardPatrol::CallToNoise(GetWorld(), Centre(), Info.Range, Info.GuardsCalled) > 0 && Called == 1)
		{
			OddLocal::Tell(LastHands.Get(), TEXT("Saat çaldı! Gardiyanlar bakmaya gidiyor."), ENotifySeverity::Success);
		}
	}
	if (Rung >= Rules.ClockRings)
	{
		bLit = false;
		BangAt = 0.f;
		NextAlarm = GetWorld()->GetTimeSeconds() + Rules.ClockRest;
		ForceNetUpdate();
	}
	return false;
}

void ACaveOddity::UpdateShop()
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (Info.Kind == ECaveOddity::Beehive && Now >= NextBeep) // G-342: they are still in there
	{
		NextBeep = Now + FMath::FRandRange(2.4, 4.2);
		if (USoundBase* Hum = URYTactileFX::FindSound(TEXT("/Game/Audio/Environment/SFX_Bee_Hum.SFX_Bee_Hum")))
		{
			URYTactileFX::Sound(this, Hum, ERYProcSfx::None, Visual->GetComponentLocation(), 0.45f, FMath::FRandRange(0.94f, 1.06f));
		}
		return;
	}
	if (Info.Kind != ECaveOddity::AlarmClock || !bLit || BangAt <= 0.f || Now < NextBeep)
	{
		return;
	}
	const FVector At = Visual->GetComponentLocation();
	if (ServerNow() < BangAt)
	{
		NextBeep = Now + 0.5;
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, At, 0.45f, FMath::FRandRange(1.55f, 1.65f));
		return;
	}
	static const TCHAR* const Path = TEXT("/Game/Audio/Environment/SFX_Mine_ElevatorBell.SFX_Mine_ElevatorBell");
	NextBeep = Now + 0.3;
	if (USoundBase* Bell = URYTactileFX::FindSound(Path))
	{
		UGameplayStatics::PlaySoundAtLocation(this, Bell, At, 1.f, FMath::FRandRange(1.75f, 1.85f), 0.f, LoudSound);
	}
	Squash.Kick(7.f); // it hops with every stroke
}
