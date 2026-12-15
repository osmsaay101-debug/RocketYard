// HUD_Notifications: status toast
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"

void UWBP_MainHUDBase::ShowStatusToast(const FText& Message, float Duration)
{
	const FString Raw = Message.ToString();
	if (Raw.IsEmpty())
	{
		return;
	}

	// 1) Concept C Radial Progress Ring (Shaft Excavation % / Ore Hit 1..5)
	if (Raw.Contains(TEXT("Asansor alti kaziliyor")))
	{
		int32 PctIdx = Raw.Find(TEXT("%"));
		if (PctIdx != INDEX_NONE)
		{
			const int32 CurPct = FMath::Clamp(FCString::Atoi(*Raw.Mid(PctIdx + 1)), 0, 95);
			if (RadialProgressMID)
			{
				RadialProgressMID->SetScalarParameterValue(TEXT("ProgressPct"), static_cast<float>(CurPct) / 95.f);
			}
			if (Txt_RadialProgressLabel)
			{
				Txt_RadialProgressLabel->SetText(FText::FromString(FString::Printf(TEXT("SAFT %%%d / %%95"), CurPct)));
			}
			if (RadialProgressRoot)
			{
				RadialProgressRoot->SetVisibility(ESlateVisibility::HitTestInvisible);
				RadialTimeRemaining = 1.9f;
			}
		}
		return;
	}

	if (Raw.Contains(TEXT("Cevher kaziliyor")))
	{
		int32 ParenIdx = Raw.Find(TEXT("("));
		if (ParenIdx != INDEX_NONE)
		{
			const int32 CurHit = FMath::Clamp(FCString::Atoi(*Raw.Mid(ParenIdx + 1)), 1, 5);
			if (RadialProgressMID)
			{
				RadialProgressMID->SetScalarParameterValue(TEXT("ProgressPct"), static_cast<float>(CurHit) / 5.f);
			}
			if (Txt_RadialProgressLabel)
			{
				Txt_RadialProgressLabel->SetText(FText::FromString(FString::Printf(TEXT("CEVHER %d / 5"), CurHit)));
			}
			if (RadialProgressRoot)
			{
				RadialProgressRoot->SetVisibility(ESlateVisibility::HitTestInvisible);
				RadialTimeRemaining = 1.9f;
			}
		}
		return;
	}

	// 2) Concept C Hazard-Striped Warning Stamp (Danger / Blocked / Missing Items / Tool Warning)
	const bool bIsCritical =
		Raw.Contains(TEXT("GIRILMEZ")) ||
		Raw.Contains(TEXT("GOCUK"))    ||
		Raw.Contains(TEXT("SOK"))      ||
		Raw.Contains(TEXT("GARDIYAN")) ||
		Raw.Contains(TEXT("BALIK KACTI")) ||
		Raw.Contains(TEXT("BALIK DENIZE KACTI")) ||
		Raw.Contains(TEXT("LAZIM"), ESearchCase::IgnoreCase)  ||
		Raw.Contains(TEXT("CEVIR"), ESearchCase::IgnoreCase)  ||
		Raw.Contains(TEXT("KAPAGINI AC"), ESearchCase::IgnoreCase) ||
		Raw.Contains(TEXT("SERT"), ESearchCase::IgnoreCase)   ||
		Raw.Contains(TEXT("SINIR"), ESearchCase::IgnoreCase);

	if (bIsCritical && HazardStampRoot && Txt_HazardStamp)
	{
		FString Compact = Raw.ToUpper();
		if (Compact.Contains(TEXT("GIRILMEZ")))
		{
			int32 OpenP = Compact.Find(TEXT("("));
			FString ProgressTail = (OpenP != INDEX_NONE) ? Compact.Mid(OpenP) : TEXT("");
			int32 LayerNum = Compact.Contains(TEXT("-2.")) ? 2 : 1;
			Compact = ProgressTail.IsEmpty()
				? FString::Printf(TEXT("GIRILMEZ • -%d. KAT"), LayerNum)
				: FString::Printf(TEXT("GIRILMEZ • -%d. KAT %s"), LayerNum, *ProgressTail);
		}
		else if (Compact.Contains(TEXT("GOCUK")))
		{
			Compact = TEXT("GOCUK! -25 CAN");
		}
		else if (Compact.Contains(TEXT("ELEKTROSOK")))
		{
			Compact = TEXT("ELEKTROSOK! YERDESIN");
		}
		else if (Compact.Len() > 42)
		{
			Compact = Compact.Left(40) + TEXT("..");
		}

		Txt_HazardStamp->SetText(FText::FromString(Compact));
		HazardStampRoot->SetVisibility(ESlateVisibility::HitTestInvisible);
		HazardTimeRemaining = FMath::Max(2.2f, Duration);
	}
}
